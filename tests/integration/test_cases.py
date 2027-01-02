"""Case service acceptance checks. Synthetic events and a disposable PostgreSQL only."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

import psycopg
from psycopg import sql

from mutex_ai.cases import (
    MAX_EVIDENCE,
    SIGNIN_FAILURES,
    CaseService,
    Conflict,
    Rule,
    Target,
)
from mutex_ai.connectors import PROVIDER, IdentityReader
from mutex_ai.contracts.gateway import Grant
from mutex_ai.policy import Policy, permitted
from tests.support.worker import WorkerCase

RULE = replace(SIGNIN_FAILURES, threshold=3, delay=timedelta(0))
TARGET = Target("c0-endpoint", "card-digest")


class CaseTests(WorkerCase):
    def setUp(self):
        self.setup_zone()
        db = self.db
        self.now = datetime.now(UTC) - timedelta(minutes=1)
        role = sql.Identifier(db.info.dbname)
        for grant in (
            "INSERT ON work,cases,case_scan,case_control,case_inbox,revisions,case_evidence,tasks,sessions",
            "UPDATE(closed_at,closed_seq,revision_limit,skipped) ON case_control",
            "UPDATE(position) ON case_scan",
            "UPDATE(rev,withdrawn_at) ON case_inbox",
        ):
            db.execute(sql.SQL("GRANT " + grant + " TO {}").format(role))
        self.manager = self.principal(
            "case-service",
            "service",
            "case.manage",
            "invoke:C0",
            "policy.issue",
            "scheduler.submit",
            "scheduler.cancel",
        )
        self.reviewer = self.principal("reviewer", "human", "case.review")
        self.asset, self.source = self.register("login")
        self.service = self.build(RULE)

    def principal(self, name, kind, *permissions):
        who = self.insert(
            "principals(tenant_id,subject,kind) VALUES(%s,%s,%s)", name, kind
        )
        role = self.insert(
            "roles(tenant_id,name,permissions) VALUES(%s,%s,%s)", name, [*permissions]
        )
        self.insert("memberships(tenant_id,principal,role) VALUES(%s,%s,%s)", who, role)
        return who

    def register(self, key):
        asset = self.insert(
            "assets(tenant_id,external_key,owner,criticality) VALUES(%s,%s,%s,'high')",
            key,
            self.admin,
        )
        source = self.insert(
            "sources(tenant_id,provider,external_key) VALUES(%s,%s,%s)", PROVIDER, key
        )
        self.insert(
            """coverage(tenant_id,asset,source,expected_interval,heartbeat)
            VALUES(%s,%s,%s,'1 hour',now())""",
            asset,
            source,
        )
        return asset, source

    def build(self, *rules, **options):
        return CaseService(self.policy, self.manager, rules, TARGET, **options)

    def event(self, kind="signin.failure", at=0, asset=None, source=None):
        event = self.insert(
            """events(tenant_id,asset,source,external_key,observed_at,kind)
            VALUES(%s,%s,%s,%s,%s,%s)""",
            asset or self.asset,
            source or self.source,
            uuid4().hex,
            self.now + timedelta(seconds=at),
            kind,
        )
        ref = "ev-" + uuid4().hex
        self.insert(
            """evidence(tenant_id,event,object_ref,digest,retain_until)
            VALUES(%s,%s,%s,'digest',now()+interval '1 day')""",
            event,
            ref,
        )
        return ref

    def burst(self, n=3, **options):
        return [self.event(at=i, **options) for i in range(n)]

    def count(self, table):
        return self.db.execute("SELECT count(*) FROM " + table).fetchone()[0]

    def evidence(self, version):
        return {
            r[0]
            for r in self.db.execute(
                """SELECT e.object_ref FROM case_evidence x
                JOIN evidence e ON e.id=x.evidence_id JOIN revisions r ON r.id=x.rev
                JOIN case_control k ON k.scope=r.scope WHERE r.version=%s""",
                (version,),
            ).fetchall()
        }

    def open(self):
        """One burst, admitted and claimed by a worker."""
        refs = self.burst()
        (case,) = self.service.tick()
        return case, self.bot.claim(["C0"]), refs

    def finish(self, lease, result="summary"):
        self.assertTrue(self.bot.finish(lease, result))

    def stored(self, reference, *, asset=None, state="review", at=0, tid=None):
        """Insert a managed case directly, without a burst or an investigation."""
        tid = tid or self.tid
        owner, asset = self.manager, asset or self.asset
        if tid != self.tid:
            self.db.execute("INSERT INTO tenants(id,name) VALUES(%s,'other')", (tid,))
            owner = self.db.execute(
                """INSERT INTO principals(tenant_id,subject,kind)
                VALUES(%s,'other','service') RETURNING id""",
                (tid,),
            ).fetchone()[0]
            self.db.execute(
                """INSERT INTO assets(tenant_id,id,external_key,owner,criticality)
                VALUES(%s,%s,'other',%s,'high')""",
                (tid, asset, owner),
            )
        scope = self.db.execute(
            """INSERT INTO work(tenant_id,reference,owner,state,created_at)
            VALUES(%s,%s,%s,%s,%s) RETURNING id""",
            (tid, reference, owner, state, self.now + timedelta(seconds=at)),
        ).fetchone()[0]
        self.db.execute(
            "INSERT INTO cases(tenant_id,scope,category,priority) VALUES(%s,%s,'test','0')",
            (tid, scope),
        )
        # A unique rule name allows several open cases for one asset.
        self.db.execute(
            """INSERT INTO case_control(tenant_id,scope,asset,rule,revision_limit,closed_at)
            VALUES(%s,%s,%s,%s,1,%s)""",
            (tid, scope, asset, reference, self.now if state == "closed" else None),
        )
        return scope

    def listed(self, **filters):
        return [r["reference"] for r in self.service.list_cases(**filters)]

    def test_list_cases_result(self):
        self.assertEqual(self.service.list_cases(), [])
        reference, _, _ = self.open()
        state = self.service.status(reference)["state"]
        self.assertEqual(
            self.service.list_cases(),
            [{"reference": reference, "state": state, "asset": self.asset}],
        )

    def test_list_cases_filters(self):
        other, _ = self.register("other")
        self.stored("a", state="review", at=3)
        self.stored("b", state="open", at=2)
        self.stored("c", state="review", at=1, asset=other)
        self.assertEqual(self.listed(), ["a", "b", "c"])
        self.assertEqual(self.listed(state="review"), ["a", "c"])
        self.assertEqual(self.listed(asset=str(self.asset)), ["a", "b"])
        self.assertEqual(self.listed(state="review", asset=other), ["c"])
        self.assertEqual(self.listed(state="open", asset=other), [])
        self.assertEqual(self.listed(asset=uuid4()), [])

    def test_list_cases_order_and_limit(self):
        for n in range(101):
            self.stored(f"n{n}", at=n)
        self.assertEqual(self.listed(), [f"n{n}" for n in range(100, 0, -1)])
        ties = {self.stored(f"t{n}", at=200): f"t{n}" for n in range(5)}
        newest = [ties[scope] for scope in sorted(ties, reverse=True)]
        self.assertEqual(self.listed()[:5], newest)

    def test_list_cases_omits_closed_by_default(self):
        self.stored("old", state="open")
        for n in range(100):
            self.stored(f"closed{n}", state="closed", at=n + 1)
        self.assertEqual(self.listed(), ["old"])
        self.assertEqual(self.listed(asset=self.asset), ["old"])
        closed = self.listed(state="closed")
        self.assertEqual((len(closed), closed[0]), (100, "closed99"))

    def test_list_cases_does_not_wait_for_the_tenant_lock(self):
        self.stored("a")
        with self.policy.tx():
            self.assertEqual(self.listed(), ["a"])
            with self.assertRaises(psycopg.errors.LockNotAvailable):
                self.service.status("a")

    def test_policy_read_cannot_write(self):
        with (
            self.assertRaises(psycopg.errors.ReadOnlySqlTransaction),
            self.policy.read() as c,
        ):
            c.execute("UPDATE work SET state='closed'")

    def test_policy_read_uses_one_snapshot(self):
        with self.policy.read() as c:
            self.assertTrue(permitted(c, self.manager, "case.manage"))
            self.db.execute(
                "DELETE FROM memberships WHERE principal=%s", (self.manager,)
            )
            self.assertTrue(permitted(c, self.manager, "case.manage"))
        with self.assertRaises(PermissionError):
            self.service.list_cases()

    def test_list_cases_does_not_scan_history(self):
        self.db.execute(
            """WITH w AS (INSERT INTO work(tenant_id,reference,owner,state,created_at)
              SELECT %(tid)s,'h'||g,%(owner)s,'closed',now()+g*interval '1 second'
              FROM generate_series(1,5000) g RETURNING tenant_id,id),
            a AS (INSERT INTO assets(tenant_id,external_key,owner,criticality)
              SELECT %(tid)s,'h'||g,%(owner)s,'high'
              FROM generate_series(1,5000) g RETURNING id)
            SELECT 1""",
            {"tid": self.tid, "owner": self.manager},
        )
        self.db.execute(
            """INSERT INTO cases(tenant_id,scope,category,priority)
            SELECT tenant_id,id,'test','0' FROM work WHERE state='closed'"""
        )
        self.db.execute(
            """INSERT INTO case_control(tenant_id,scope,asset,rule,revision_limit,closed_at)
            SELECT w.tenant_id,w.id,a.id,'r',1,now() FROM work w JOIN assets a
            ON (a.tenant_id,a.external_key)=(w.tenant_id,w.reference)"""
        )
        self.stored("a")
        self.db.execute("ANALYZE work")
        self.db.execute("ANALYZE case_control")
        read = self.policy.read

        @contextmanager
        def explained():
            with read() as c:
                # Explain the case query only, as the restricted service role.
                def execute(query, params=None):
                    prefix = "EXPLAIN " if "FROM case_control" in query else ""
                    return c.execute(prefix + query, params)

                yield Mock(wraps=c, execute=execute)

        for filters in (
            {},
            {"state": "review"},
            {"state": "closed"},
            {"asset": self.asset},
            {"state": "closed", "asset": self.asset},
        ):
            with (
                self.subTest(filters),
                patch.object(self.policy, "read", explained),
            ):
                lines = [r["QUERY PLAN"] for r in self.service.list_cases(**filters)]
                self.assertTrue(lines)
                self.assertNotIn("Seq Scan", "\n".join(lines), lines)

    def test_list_cases_excludes_other_tenants(self):
        self.stored("mine")
        self.stored("theirs", asset=uuid4(), tid=uuid4())
        self.assertEqual(self.listed(), ["mine"])

    def test_list_cases_checks_permission_then_input(self):
        denied = CaseService(self.policy, self.reviewer, [RULE], TARGET)
        for filters in ({}, {"asset": "x"}, {"state": "x"}):
            with self.subTest(denied=filters), self.assertRaises(PermissionError):
                denied.list_cases(**filters)
        for filters in (
            {"asset": "x"},
            {"asset": ""},
            {"state": "opne"},
            {"state": ""},
            {"state": 5},
            {"state": ["review"]},
        ):
            with self.subTest(invalid=filters), self.assertRaises(ValueError):
                self.service.list_cases(**filters)

    def test_threshold_and_benign_control(self):
        self.burst(2)
        self.event(at=-900)
        self.event("signin.success", at=1)
        self.assertEqual(self.service.tick(), [])
        self.assertEqual(self.count("cases"), 0)
        # The same number of failures on another asset does not add up.
        asset, source = self.register("other")
        self.burst(2, asset=asset, source=source)
        self.assertEqual(self.service.tick(), [])
        self.event(at=3)
        self.assertEqual(len(self.service.tick()), 1)
        self.assertEqual(self.count("cases"), 1)

    def test_concurrent_delivery_opens_one_case(self):
        refs = self.burst()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: self.service.tick(), range(8)))
        self.assertEqual(self.count("cases"), 1)
        self.assertEqual(self.count("case_inbox"), 3)
        self.assertEqual(self.evidence(1), set(refs))
        self.assertEqual(self.count("tasks"), 1)
        self.assertFalse(self.service.correlate(RULE.name))

    def test_admission_reaches_b1_evidence(self):
        success = self.event("signin.success", at=4)
        case, lease, refs = self.open()
        self.assertEqual(self.service.status(case)["state"], "investigating")
        message = self.service.request(lease.task)
        self.assertEqual(message.payload.caseRef, case)
        self.assertEqual(message.payload.trigger, RULE.name)
        self.assertEqual(message.revision, 1)
        self.pin(case)
        resources = [str(self.asset), *refs, success]
        lead = self.job("B0", lease.task, resources=resources)
        task = self.job("B1", lead, resources=resources)
        b1 = self.bot.claim(["B1"])
        self.assertEqual(b1.task, task)
        job, token = self.db.execute(
            """SELECT job_key,tool_token FROM tasks t JOIN execution_grants g
            ON g.task=t.id WHERE t.id=%s""",
            (task,),
        ).fetchone()
        grant = Grant(
            sub="B1",
            tenant=str(self.tid),
            zone="operations",
            scopeRef=case,
            revision=1,
            jobId=job,
            jti=str(token),
            scope="tool:identity.read",
        )
        reader = IdentityReader(
            self.bot.authority(b1),
            self.source,
            self.now - timedelta(minutes=1),
            self.now + timedelta(minutes=1),
        )
        result = asyncio.run(
            reader(
                grant,
                "tool:identity.read",
                {"assetRef": str(self.asset), "limit": 10, "cursor": None},
            )
        )
        self.assertEqual(
            [o["kind"] for o in result["observations"]],
            ["signin.success"] + ["signin.failure"] * 3,
        )

    def test_events_during_a_run_become_one_revision(self):
        case, lease, refs = self.open()
        later = []
        for i in range(5):
            later.append(self.event(at=10 + i))
            self.service.tick()
            self.assertTrue(self.bot.heartbeat(lease))
        self.assertEqual(self.service.status(case)["version"], 1)
        self.assertEqual(self.service.status(case)["waiting"], 5)
        self.finish(lease)
        self.service.tick()
        self.assertEqual(self.service.status(case)["version"], 2)
        self.assertEqual(self.evidence(2), {*refs, *later})
        self.assertEqual(self.evidence(1), set(refs))
        self.finish(self.bot.claim(["C0"]), "second")
        self.service.tick()
        status = self.service.status(case)
        self.assertEqual(
            (status["state"], status["version"], status["waiting"], status["result"]),
            ("review", 2, 0, "second"),
        )

    def test_batching_delay(self):
        service = self.build(replace(RULE, delay=timedelta(hours=1)))
        self.burst()
        (case,) = service.tick()
        self.assertEqual(service.status(case)["version"], 0)
        self.db.execute(
            "UPDATE case_inbox SET received_at=now()-interval '2 hours' WHERE ctid="
            "(SELECT ctid FROM case_inbox LIMIT 1)"
        )
        service.tick()
        self.assertEqual(service.status(case)["version"], 1)

    def test_revision_limit_needs_a_person(self):
        self.service = self.build(replace(RULE, max_revisions=1))
        case, lease, _ = self.open()
        self.event(at=10)
        self.finish(lease)
        for _ in range(3):
            self.service.tick()
        status = self.service.status(case)
        self.assertEqual(
            (status["state"], status["version"], status["waiting"]), ("review", 1, 1)
        )
        self.assertEqual(self.service.reinvestigate(self.reviewer, case, 1), 2)
        self.assertEqual(self.service.status(case)["state"], "investigating")

    def test_revision_size_cap_is_reported(self):
        refs = self.burst(MAX_EVIDENCE + 5)
        (case,) = self.service.tick()
        self.assertEqual(self.evidence(1), set(refs[5:]))
        status = self.service.status(case)
        self.assertEqual((status["omitted"], status["waiting"]), (5, 0))

    def test_flood_is_read_in_batches_and_keeps_rare_kinds(self):
        with patch("mutex_ai.cases.BATCH", 50):
            self.burst(70)
            success = self.event("signin.success", at=5)
            self.burst(70)
            self.assertTrue(self.service.correlate(RULE.name))
            (case,) = self.service.tick()
            self.assertFalse(self.service.correlate(RULE.name))
        status = self.service.status(case)
        self.assertEqual((status["version"], status["omitted"]), (1, 41))
        self.assertEqual(len(self.evidence(1)), MAX_EVIDENCE)
        self.assertIn(success, self.evidence(1))

    def test_burst_across_batches_and_late_events(self):
        # Arrival order is not event order. The last arrival falls in the middle.
        for at in (0, 200, 100):
            self.assertEqual(self.service.tick(), [])
            ref = self.event(at=at - 300)
        (case,) = self.service.tick()
        self.assertEqual(len(self.evidence(1)), 3)
        self.assertIn(ref, self.evidence(1))
        self.assertEqual(self.service.status(case)["version"], 1)

    def test_failed_step_leaves_nothing_behind(self):
        self.burst()
        with (
            patch.object(
                self.service.supervisor, "_enqueue", side_effect=RuntimeError("crash")
            ),
            self.assertLogs("mutex_ai.cases", level="ERROR"),
        ):
            self.service.tick()
        for table in ("tasks", "sessions", "execution_grants", "execution_queue"):
            self.assertEqual(self.count(table), 0, table)
        (case,) = self.service.tick()
        self.assertEqual(self.service.status(case)["version"], 1)
        self.assertEqual(self.count("tasks"), 1)
        self.assertIsNotNone(self.bot.claim(["C0"]))

    def test_denied_admission_is_audited_and_retried(self):
        self.burst()
        self.assertTrue(self.policy.stop(self.admin, role="C0"))
        (case,) = self.service.tick()
        self.assertEqual(self.count("tasks"), 0)
        self.assertEqual(self.service.status(case)["state"], "open")
        self.assertEqual(
            self.db.execute(
                "SELECT count(*) FROM audit WHERE details_ref='admission_denied'"
            ).fetchone()[0],
            1,
        )
        self.assertTrue(self.policy.stop(self.admin, role="C0", resume=True))
        self.service.tick()
        status = self.service.status(case)
        self.assertEqual((status["state"], status["version"]), ("investigating", 1))

    def test_overdue_and_failed_runs_go_to_review(self):
        case, lease, _ = self.open()
        self.db.execute("UPDATE tasks SET deadline=now() WHERE id=%s", (lease.task,))
        self.service.tick()
        status = self.service.status(case)
        self.assertEqual((status["state"], status["outcome"]), ("review", "canceled"))
        self.assertFalse(self.bot.heartbeat(lease))

    def test_withdrawn_evidence_stops_the_run(self):
        case, lease, refs = self.open()
        child = self.job_for(case, lease)
        self.assertEqual(self.service.withdraw(self.reviewer, case, refs[0]), 2)
        self.assertFalse(self.bot.heartbeat(lease))
        self.assertEqual(self.state(child), "canceled")
        self.assertEqual(self.evidence(2), set(refs[1:]))
        self.assertEqual(self.service.status(case)["state"], "investigating")
        with self.assertRaisesRegex(Conflict, "evidence"):
            self.service.withdraw(self.reviewer, case, refs[0])
        # It is not picked up again. Losing all evidence leaves the case with a person.
        self.service.tick()
        self.assertEqual(self.service.status(case)["version"], 2)
        for ref in refs[1:]:
            self.service.withdraw(self.reviewer, case, ref)
        self.assertEqual(self.evidence(4), set())
        self.service.tick()
        self.assertEqual(self.service.status(case)["state"], "review")

    def pin(self, case):
        self.rev = self.db.execute(
            """SELECT r.id FROM revisions r JOIN work w ON w.id=r.scope
            WHERE w.reference=%s ORDER BY version DESC LIMIT 1""",
            (case,),
        ).fetchone()[0]

    def job_for(self, case, lease):
        self.pin(case)
        return self.job("B0", lease.task)

    def test_closure_rules_and_reopening(self):
        case, lease, _ = self.open()
        with self.assertRaisesRegex(Conflict, "state"):
            self.service.close(self.reviewer, case, 1)
        self.finish(lease)
        self.service.tick()
        with self.assertRaisesRegex(Conflict, "revision changed"):
            self.service.close(self.reviewer, case, 0)
        self.event(at=10)
        self.service.correlate(RULE.name)
        with self.assertRaisesRegex(Conflict, "waiting evidence"):
            self.service.close(self.reviewer, case, 1)
        self.service.tick()
        lease = self.bot.claim(["C0"])
        self.assertTrue(self.bot.reserve(lease, "effect"))
        self.finish_unconfirmed(lease)
        self.service.tick()
        with self.assertRaisesRegex(Conflict, "unresolved effect"):
            self.service.close(self.reviewer, case, 2)
        self.db.execute("UPDATE execution_effects SET receipt_ref='receipt'")
        self.service.close(self.reviewer, case, 2)
        self.assertEqual(self.service.status(case)["state"], "closed")
        self.assertEqual(self.service.tick(), [])
        with self.assertRaisesRegex(Conflict, "closed"):
            self.service.reinvestigate(self.reviewer, case, 2)
        # A single new failure is not a new burst. A burst reopens the same case.
        self.event(at=20)
        self.assertEqual(self.service.tick(), [])
        self.event(at=21)
        self.event(at=22)
        self.assertEqual(self.service.tick(), [case])
        self.assertEqual(self.service.status(case)["version"], 3)

    def finish_unconfirmed(self, lease):
        self.assertEqual(self.ops.cancel(lease.task), 1)

    def test_old_closed_case_is_not_reused(self):
        case, lease, _ = self.open()
        self.finish(lease)
        self.service.tick()
        self.service.close(self.reviewer, case, 1)
        self.db.execute("UPDATE case_control SET closed_at=now()-interval '8 days'")
        for i in range(3):
            self.event(at=20 + i)
        (other,) = self.service.tick()
        self.assertNotEqual(other, case)

    def test_open_proposal_holds_new_revisions(self):
        case, lease, _ = self.open()
        rev = self.db.execute(
            "SELECT rev FROM tasks WHERE id=%s", (lease.task,)
        ).fetchone()[0]
        policy = self.insert(
            "policies(tenant_id,name,version,document_ref) VALUES(%s,'p',1,'doc')"
        )
        proposal = self.insert(
            """proposals(tenant_id,rev,asset,policy,requester,task,playbook,parameters_ref,
            digest,recovery_ref,expires_at)
            VALUES(%s,%s,%s,%s,%s,%s,'book','params','digest','restore',now()+interval '1 hour')""",
            rev,
            self.asset,
            policy,
            self.manager,
            lease.task,
        )
        self.event(at=10)
        self.finish(lease)
        self.service.tick()
        self.assertEqual(self.service.status(case)["version"], 1)
        for action in (self.service.close, self.service.reinvestigate):
            with self.assertRaisesRegex(Conflict, "open proposal"):
                action(self.reviewer, case, 1)
        self.insert(
            """approvals(tenant_id,proposal,requester,reviewer,decision,valid_until)
            VALUES(%s,%s,%s,%s,'deny',now()+interval '1 hour')""",
            proposal,
            self.manager,
            self.reviewer,
        )
        self.service.tick()
        self.assertEqual(self.service.status(case)["version"], 2)

    def test_permissions_and_tenants(self):
        case, lease, refs = self.open()
        outsider = CaseService(self.policy, self.worker, [RULE], TARGET)
        for call in (
            outsider.tick,
            lambda: outsider.status(case),
            lambda: self.service.withdraw(self.worker, case, refs[0]),
            lambda: self.service.close(self.manager, case, 1),
        ):
            with self.assertRaises(PermissionError):
                call()
        # A service identity cannot review even if someone grants it the permission.
        self.db.execute(
            "UPDATE roles SET permissions=array_append(permissions,'case.review') WHERE name='case-service'"
        )
        with self.assertRaises(PermissionError):
            self.service.close(self.manager, case, 1)
        foreign = Policy(self.policy.pool, "operations", uuid4())
        with self.assertRaises(PermissionError):
            CaseService(foreign, self.manager, [RULE], TARGET).status(case)
        with self.assertRaises(Conflict):
            self.service.request(uuid4())
        self.assertTrue(self.bot.heartbeat(lease))
        # Refused reviewer actions leave an audit record despite the rollback.
        refused = self.db.execute(
            "SELECT actor,details_ref FROM audit WHERE details_ref LIKE 'refused_%'"
        ).fetchall()
        self.assertCountEqual(
            refused,
            [
                (self.worker, "refused_withdraw"),
                (self.manager, "refused_close"),
                (self.manager, "refused_close"),
            ],
        )

    def test_database_allows_one_open_case(self):
        from psycopg.errors import UniqueViolation

        self.open()
        scope = self.insert(
            "work(tenant_id,reference,owner,state) VALUES(%s,'second',%s,'open')",
            self.admin,
        )
        self.insert(
            "cases(tenant_id,scope,category,priority) VALUES(%s,%s,'x','0')", scope
        )
        with self.assertRaises(UniqueViolation):
            self.db.execute(
                """INSERT INTO case_control(tenant_id,scope,asset,rule,revision_limit)
                VALUES(%s,%s,%s,%s,1)""",
                (self.tid, scope, self.asset, RULE.name),
            )

    def test_configuration(self):
        valid = {
            "name": "x",
            "trigger": ("a",),
            "threshold": 1,
            "window": timedelta(minutes=1),
        }
        Rule(**valid)
        for bad in (
            {"name": "bad name"},
            {"trigger": ()},
            {"threshold": 0},
            {"window": timedelta(days=2)},
            {"priority": 10},
            {"delay": timedelta(seconds=-1)},
        ):
            with self.assertRaises(ValueError):
                Rule(**{**valid, **bad})
        for rules, options in (
            ([], {}),
            ([RULE, RULE], {}),
            ([RULE], {"deadline": 301}),
        ):
            with self.assertRaises(ValueError):
                self.build(*rules, **options)
