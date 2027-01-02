"""Deterministic case service: correlation, revisions, C0 admission and closure.

Operations zone only. Never calls a model. Every step is one short transaction
under the tenant lock, so a crash leaves either the whole step or none of it.
"""

import functools
import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, timedelta
from uuid import UUID, uuid4

from sqlalchemy import column, select, table
from sqlalchemy.dialects.postgresql import psycopg

from .contracts.models import AGENTS, IO
from .policy import Limits, one, permitted, record
from .supervisor import Supervisor

LOG = logging.getLogger(__name__)
MAX_EVIDENCE = 100  # One read tool page and the contract limit for reference lists.
BATCH = 1000  # Events read per transaction, so a flood cannot hold the tenant lock.
MAX_BATCHES = 20  # Per tick. The position is saved, so the next tick continues.
AUTOMATIC = ("open", "investigating", "review")
FINAL = ("completed", "failed", "rejected", "canceled")
# One investigation: C0, B0, five analysts and one Purple review, each retried.
SHARED = Limits(runs=39, models=80, attempts=100, tools=100, dispatches=39)


class Conflict(Exception):
    """The case changed or is not in a state that permits this request."""


def reviewed(action):
    """Audit a refused reviewer action. Its own transaction has rolled back."""

    @functools.wraps(action)
    def wrapper(self, reviewer, *args):
        try:
            return action(self, reviewer, *args)
        except (Conflict, PermissionError):
            self._refused(reviewer, action.__name__)
            raise

    return wrapper


@dataclass(frozen=True)
class Rule:
    """Trusted deployment configuration. Never built from event content."""

    name: str
    trigger: tuple[str, ...]
    threshold: int
    window: timedelta
    context: tuple[str, ...] = ()
    priority: int = 0
    delay: timedelta = timedelta(seconds=30)
    lookback: timedelta = timedelta(days=1)
    reopen: timedelta = timedelta(days=7)
    max_revisions: int = 10

    def __post_init__(self):
        zero = timedelta(0)
        if (
            not self.name.replace("-", "").isalnum()
            or len(self.name) > 40
            or not self.trigger
            or not 1 <= self.threshold <= MAX_EVIDENCE
            or not 0 <= self.priority <= 9
            or self.max_revisions < 1
            or not zero < self.window <= self.lookback
            or min(self.delay, self.reopen) < zero
        ):
            raise ValueError("rule")


SIGNIN_FAILURES = Rule(
    name="signin-failures",
    trigger=("signin.failure", "signin.invalid_password"),
    context=("signin.success",),
    threshold=5,
    window=timedelta(minutes=5),
)


@dataclass(frozen=True)
class Target:
    """Reviewed C0 peer registration. Supplied by the deployment."""

    endpoint_key: str
    card_digest: str


class CaseService:
    """One tenant and one authenticated service principal per instance."""

    def __init__(self, policy, actor, rules, target, *, deadline=300):
        if policy.zone != "operations":
            raise ValueError("operations only")
        self.rules = {r.name: r for r in rules}
        if not self.rules or len(self.rules) != len(rules):
            raise ValueError("rules")
        # A grant lives at most 300 seconds, so a longer root could never finish.
        if type(deadline) is not int or not 1 <= deadline <= 300:
            raise ValueError("deadline")
        self.policy, self.tid = policy, policy.tenant
        self.actor, self.target, self.deadline = UUID(str(actor)), target, deadline
        self.supervisor = Supervisor(policy, actor)

    # Automatic processing

    def tick(self):
        """Attach new evidence, then move each open case as far as it can go."""
        for name in self.rules:
            for _ in range(MAX_BATCHES):
                if not self.correlate(name):
                    break
        with self.policy.tx() as c:
            self._manage(c)
            c.execute(
                """SELECT w.reference FROM case_control k
                JOIN work w ON (w.tenant_id,w.id)=(k.tenant_id,k.scope)
                WHERE k.tenant_id=%s AND k.closed_at IS NULL AND w.state=ANY(%s)
                ORDER BY w.created_at,w.id""",
                (self.tid, list(AUTOMATIC)),
            )
            cases = [r["reference"] for r in c.fetchall()]
        for reference in cases:
            try:
                self.advance(reference)
            except Exception:  # noqa: BLE001 - one bad case must not stop the others
                LOG.error("Case step failed. Check case audit and scheduler health.")
        return cases

    def correlate(self, name):
        """Read one batch of new events for a rule. Return False when caught up."""
        rule = self.rules[name]
        with self.policy.tx() as c:
            self._manage(c)
            c.execute(
                "INSERT INTO case_scan(tenant_id,rule,position) VALUES(%s,%s,0) ON CONFLICT DO NOTHING",
                (self.tid, name),
            )
            start = self._position(c, name)
            batch = one(
                c,
                """SELECT max(seq) AS top,count(*) AS n FROM (SELECT seq FROM events
                WHERE tenant_id=%s AND seq>%s ORDER BY seq LIMIT %s) v""",
                self.tid,
                start,
                BATCH,
            )
            if not batch["n"]:
                return False
            top = batch["top"]
            # Existing cases take this batch. A new case also takes the earlier
            # events of its burst.
            work = [(case,) for case in self._touched(c, name, start, top)]
            for asset, floor, since in self._bursts(c, rule, start, top):
                work.append((self._open_case(c, rule, asset), floor, since))
            for case, *burst in work:
                self._attach(c, rule, case, start, top, *burst)
            c.execute(
                "UPDATE case_scan SET position=%s WHERE tenant_id=%s AND rule=%s",
                (top, self.tid, name),
            )
            return batch["n"] == BATCH

    def advance(self, reference):
        """Collect a finished root, then start the next revision when it is due."""
        with self.policy.tx() as c:
            self._manage(c)
            case = self._case(c, reference)
            if case["closed_at"] or case["state"] not in AUTOMATIC:
                return case["state"]
            rule = self.rules.get(case["rule"])
            if not rule:
                raise ValueError("case rule is not configured")
            root = self._root(c, case)
            if root and root["status"] not in FINAL:
                if not root["overdue"]:
                    return case["state"]
                self.supervisor._cancel_tree(c, root["id"])
                root = self._root(c, case)
            if case["state"] == "investigating":
                # Failure is never closure. A person sees every outcome.
                self._state(c, case, "review", "investigation_" + root["status"])
            if self._proposal(c, case):
                return case["state"]
            latest = self._latest(c, case)
            waiting = self._waiting(c, case)
            if waiting["total"] and (waiting["oldest"] + rule.delay <= waiting["now"]):
                if case["version"] < case["revision_limit"]:
                    latest = self._snapshot(c, case, "evidence")
                elif case["state"] != "review":
                    self._state(c, case, "review", "revision_limit")
            # Also retries an admission that policy refused earlier.
            if latest and not self._root(c, case, latest["id"]):
                self._admit(c, case, latest, rule)
            return case["state"]

    # Reviewer actions

    @reviewed
    def reinvestigate(self, reviewer, reference, version):
        """Start a fresh revision with a fresh budget, even past the automatic limit."""
        with self.policy.tx() as c:
            case = self._review(c, reviewer, reference, version)
            self._quiet(c, case)
            if case["state"] not in AUTOMATIC:
                raise Conflict("state")
            self._raise_limit(c, case, 1)
            latest = self._snapshot(c, case, "reviewer", reviewer)
            if not self._admit(c, case, latest, self.rules[case["rule"]]):
                raise Conflict("admission denied")  # Rolls back the revision too.
            return latest["version"]

    @reviewed
    def withdraw(self, reviewer, reference, evidence_ref):
        """Remove wrong evidence now. Stops work that could already have read it."""
        with self.policy.tx() as c:
            case = self._review(c, reviewer, reference)
            if case["state"] not in AUTOMATIC:
                raise Conflict("state")
            row = one(
                c,
                """UPDATE case_inbox b SET withdrawn_at=clock_timestamp() FROM evidence e
                WHERE b.tenant_id=%s AND b.scope=%s AND b.withdrawn_at IS NULL
                AND (e.tenant_id,e.id)=(b.tenant_id,b.evidence_id) AND e.object_ref=%s
                RETURNING b.evidence_id,b.rev""",
                self.tid,
                case["id"],
                evidence_ref,
            )
            if not row:
                raise Conflict("evidence")
            self._log(c, "withdrawn", reviewer)
            latest = self._latest(c, case)
            if not latest or not one(
                c,
                "SELECT 1 FROM case_evidence WHERE tenant_id=%s AND rev=%s AND evidence_id=%s",
                self.tid,
                latest["id"],
                row["evidence_id"],
            ):
                return case["version"]
            root = self._root(c, case)
            if root and root["status"] not in FINAL:
                self.supervisor._cancel_tree(c, root["id"])
            # The new revision also invalidates proposals based on this evidence.
            self._raise_limit(c, case, 1)
            latest = self._snapshot(c, case, "withdrawal", reviewer)
            if not self._admit(c, case, latest, self.rules[case["rule"]]):
                self._state(c, case, "review", "evidence_withdrawn")
            return latest["version"]

    @reviewed
    def close(self, reviewer, reference, version):
        """Close as benign. Verified remediation needs the executor, not built yet."""
        with self.policy.tx() as c:
            case = self._review(c, reviewer, reference, version)
            if case["state"] != "review":
                raise Conflict("state")
            self._quiet(c, case)
            if self._waiting(c, case)["total"]:
                raise Conflict("waiting evidence")
            if one(
                c,
                """SELECT 1 FROM execution_effects x
                JOIN tasks t ON (t.tenant_id,t.id)=(x.tenant_id,x.task)
                JOIN revisions r ON (r.tenant_id,r.id)=(t.tenant_id,t.rev)
                WHERE x.tenant_id=%s AND r.scope=%s AND x.receipt_ref IS NULL""",
                self.tid,
                case["id"],
            ):
                raise Conflict("unresolved effect")
            c.execute(
                """UPDATE case_control SET closed_at=clock_timestamp(),closed_seq=%s
                WHERE tenant_id=%s AND scope=%s""",
                (self._position(c, case["rule"]), self.tid, case["id"]),
            )
            self._state(c, case, "closed", "closed_benign", reviewer)

    # Reads

    def list_cases(self, *, state=None, asset=None):
        """Return up to 100 recent managed cases for this service's tenant."""
        work = table(
            "work",
            *(
                column(k)
                for k in ("tenant_id", "id", "created_at", "reference", "state")
            ),
        )
        control = table(
            "case_control", column("tenant_id"), column("scope"), column("asset")
        )
        query = (
            select(work.c.reference, work.c.state, control.c.asset)
            .join_from(
                work,
                control,
                (control.c.tenant_id == work.c.tenant_id)
                & (control.c.scope == work.c.id),
            )
            .where(work.c.tenant_id == self.tid)
            .order_by(work.c.created_at.desc(), work.c.id.desc())
            .limit(100)
        )
        if state is not None:
            query = query.where(work.c.state == state)
        if asset is not None:
            query = query.where(control.c.asset == UUID(str(asset)))
        # Compile for the existing Psycopg cursor so authorization and the read
        # share the same transaction, role and tenant-local settings.
        statement = query.compile(dialect=psycopg.dialect())
        with self.policy.tx() as c:
            self._manage(c)
            c.execute(str(statement), statement.params)
            return c.fetchall()

    def status(self, reference):
        with self.policy.tx() as c:
            self._manage(c)
            case = self._case(c, reference)
            latest, root = self._latest(c, case), self._root(c, case)
            omitted = 0
            if latest:
                omitted = one(
                    c,
                    """SELECT count(*) AS n FROM case_inbox b
                    WHERE b.tenant_id=%s AND b.scope=%s AND b.rev IS NOT NULL
                    AND b.withdrawn_at IS NULL AND NOT EXISTS (SELECT 1 FROM case_evidence x
                      WHERE x.tenant_id=b.tenant_id AND x.rev=%s AND x.evidence_id=b.evidence_id)""",
                    self.tid,
                    case["id"],
                    latest["id"],
                )["n"]
            return {
                "state": case["state"],
                "version": case["version"],
                "waiting": self._waiting(c, case)["total"],
                "omitted": omitted + case["skipped"],
                "task": root and root["id"],
                "outcome": root and root["status"],
                "result": root and root["result_ref"],
            }

    def request(self, task):
        """Rebuild the C0 request for a worker and prove it matches the admitted one."""
        with self.policy.tx() as c:
            self._manage(c)
            t = one(
                c,
                """SELECT t.job_key,t.request_digest,t.deadline,r.version,w.reference,k.rule
                FROM tasks t JOIN revisions r ON (r.tenant_id,r.id)=(t.tenant_id,t.rev)
                JOIN work w ON (w.tenant_id,w.id)=(r.tenant_id,r.scope)
                JOIN case_control k ON (k.tenant_id,k.scope)=(w.tenant_id,w.id)
                WHERE t.tenant_id=%s AND t.id=%s AND t.parent IS NULL AND t.initiator=%s""",
                self.tid,
                UUID(str(task)),
                self.actor,
            )
        if not t:
            raise Conflict("task")
        message, digest = self._message(
            t["reference"], t["version"], t["job_key"], t["rule"], t["deadline"]
        )
        if digest != t["request_digest"]:
            raise Conflict("request digest")
        return message

    # Transaction steps. The tenant lock is held by the caller.

    def _log(self, c, reason, actor=None, task=None):
        record(c, self.tid, actor or self.actor, task, "case", reason)

    def _refused(self, reviewer, name):
        with self.policy.tx() as c:
            # An unknown identity cannot be an audit actor. Name the service instead.
            for actor in (UUID(str(reviewer)), self.actor):
                if one(
                    c,
                    "SELECT 1 FROM principals WHERE tenant_id=%s AND id=%s",
                    self.tid,
                    actor,
                ):
                    self._log(c, "refused_" + name, actor)
                    return

    def _manage(self, c):
        if not permitted(c, self.actor, "case.manage"):
            raise PermissionError("case service permission denied")

    def _case(self, c, reference):
        case = one(
            c,
            """SELECT w.id,w.reference,w.state,k.asset,k.rule,k.closed_at,k.skipped,
            k.revision_limit,coalesce((SELECT max(version) FROM revisions r
              WHERE r.tenant_id=w.tenant_id AND r.scope=w.id),0) AS version
            FROM work w JOIN case_control k ON (k.tenant_id,k.scope)=(w.tenant_id,w.id)
            WHERE w.tenant_id=%s AND w.reference=%s FOR UPDATE OF w""",
            self.tid,
            reference,
        )
        if not case:
            raise Conflict("unknown case")
        return case

    def _review(self, c, reviewer, reference, version=None):
        self._manage(c)
        reviewer = UUID(str(reviewer))
        if not permitted(c, reviewer, "case.review") or not one(
            c,
            "SELECT 1 FROM principals WHERE tenant_id=%s AND id=%s AND kind='human'",
            self.tid,
            reviewer,
        ):
            raise PermissionError("case review denied")
        case = self._case(c, reference)
        if case["closed_at"]:
            raise Conflict("closed")
        # Refuse a decision made on a revision the reviewer did not see.
        if version is not None and version != case["version"]:
            raise Conflict("revision changed")
        if case["rule"] not in self.rules:
            raise ValueError("case rule is not configured")
        return case

    def _quiet(self, c, case):
        root = self._root(c, case)
        if root and root["status"] not in FINAL:
            raise Conflict("investigation running")
        if self._proposal(c, case):
            raise Conflict("open proposal")

    def _state(self, c, case, state, reason, actor=None):
        c.execute(
            "UPDATE work SET state=%s WHERE tenant_id=%s AND id=%s",
            (state, self.tid, case["id"]),
        )
        case["state"] = state
        self._log(c, reason, actor)

    def _raise_limit(self, c, case, extra):
        limit = max(case["revision_limit"], case["version"] + extra)
        c.execute(
            "UPDATE case_control SET revision_limit=%s WHERE tenant_id=%s AND scope=%s",
            (limit, self.tid, case["id"]),
        )

    def _latest(self, c, case):
        return one(
            c,
            """SELECT id,version,snapshot_ref FROM revisions WHERE tenant_id=%s AND scope=%s
            ORDER BY version DESC LIMIT 1""",
            self.tid,
            case["id"],
        )

    def _root(self, c, case, rev=None):
        return one(
            c,
            """SELECT t.id,t.status,t.deadline<=clock_timestamp() AS overdue,q.result_ref
            FROM tasks t JOIN revisions r ON (r.tenant_id,r.id)=(t.tenant_id,t.rev)
            LEFT JOIN execution_queue q ON (q.tenant_id,q.task)=(t.tenant_id,t.id)
            WHERE t.tenant_id=%s AND r.scope=%s AND t.parent IS NULL
            AND (%s::uuid IS NULL OR r.id=%s) ORDER BY r.version DESC LIMIT 1""",
            self.tid,
            case["id"],
            rev,
            rev,
        )

    def _proposal(self, c, case):
        """An undenied, unexpired proposal. A new revision would invalidate it."""
        return one(
            c,
            """SELECT 1 FROM proposals p JOIN revisions r ON (r.tenant_id,r.id)=(p.tenant_id,p.rev)
            WHERE p.tenant_id=%s AND r.scope=%s AND r.version=%s
            AND p.expires_at>clock_timestamp() AND NOT EXISTS (SELECT 1 FROM approvals a
              WHERE (a.tenant_id,a.proposal)=(p.tenant_id,p.id) AND a.decision='deny')""",
            self.tid,
            case["id"],
            case["version"],
        )

    def _waiting(self, c, case):
        return one(
            c,
            """SELECT count(*) AS total,min(b.received_at) AS oldest,clock_timestamp() AS now
            FROM case_inbox b JOIN evidence e ON (e.tenant_id,e.id)=(b.tenant_id,b.evidence_id)
            WHERE b.tenant_id=%s AND b.scope=%s AND b.rev IS NULL
            AND b.withdrawn_at IS NULL AND e.retain_until>clock_timestamp()""",
            self.tid,
            case["id"],
        )

    def _position(self, c, name):
        row = one(
            c,
            "SELECT position FROM case_scan WHERE tenant_id=%s AND rule=%s",
            self.tid,
            name,
        )
        return row["position"] if row else 0

    def _touched(self, c, name, start, top):
        c.execute(
            """SELECT w.reference FROM case_control k
            JOIN work w ON (w.tenant_id,w.id)=(k.tenant_id,k.scope)
            WHERE k.tenant_id=%s AND k.rule=%s AND k.closed_at IS NULL
            AND k.asset IN (SELECT asset FROM events
              WHERE tenant_id=%s AND seq>%s AND seq<=%s)""",
            (self.tid, name, self.tid, start, top),
        )
        return [self._case(c, r["reference"]) for r in c.fetchall()]

    def _bursts(self, c, rule, start, top):
        """Find assets without an open case where a new event completes a burst."""
        # Reads at most threshold-1 neighbors on each side of every new event. Row
        # security keeps computed bounds out of an index scan, so they are columns.
        c.execute(
            """WITH fresh AS MATERIALIZED (
              SELECT i.asset,i.seq,i.observed_at,i.observed_at-%(window)s AS low,
              i.observed_at+%(window)s AS high,coalesce((SELECT max(k.closed_seq)
                FROM case_control k WHERE k.tenant_id=i.tenant_id AND k.asset=i.asset
                AND k.rule=%(rule)s),0) AS floor
              FROM events i WHERE i.tenant_id=%(tid)s AND i.seq>%(start)s AND i.seq<=%(top)s
              AND i.kind=ANY(%(trigger)s) AND i.observed_at>clock_timestamp()-%(lookback)s
              AND NOT EXISTS (SELECT 1 FROM case_control k WHERE k.tenant_id=i.tenant_id
                AND k.asset=i.asset AND k.rule=%(rule)s AND k.closed_at IS NULL)
            ) SELECT f.asset,f.floor,f.observed_at,
              ARRAY(SELECT n.observed_at FROM events n WHERE n.tenant_id=%(tid)s
                AND n.asset=f.asset AND n.kind=ANY(%(trigger)s) AND n.seq>f.floor
                AND n.seq<=%(top)s AND (n.observed_at,n.seq)<(f.observed_at,f.seq)
                AND n.observed_at>=f.low
                ORDER BY n.observed_at DESC,n.seq DESC LIMIT %(near)s) AS before,
              ARRAY(SELECT n.observed_at FROM events n WHERE n.tenant_id=%(tid)s
                AND n.asset=f.asset AND n.kind=ANY(%(trigger)s) AND n.seq>f.floor
                AND n.seq<=%(top)s AND (n.observed_at,n.seq)>(f.observed_at,f.seq)
                AND n.observed_at<=f.high
                ORDER BY n.observed_at,n.seq LIMIT %(near)s) AS after
            FROM fresh f""",
            {
                "tid": self.tid,
                "rule": rule.name,
                "start": start,
                "top": top,
                "trigger": list(rule.trigger),
                "window": rule.window,
                "lookback": rule.lookback,
                "near": rule.threshold - 1,
            },
        )
        found = {}
        for row in c.fetchall():
            times = sorted([*row["before"], row["observed_at"], *row["after"]])
            for first, last in zip(times, times[rule.threshold - 1 :], strict=False):
                if last - first <= rule.window:
                    since = last - rule.window
                    _, known = found.get(row["asset"], (0, since))
                    found[row["asset"]] = (row["floor"], min(known, since))
        return [(asset, *v) for asset, v in found.items()]

    def _open_case(self, c, rule, asset):
        """Reopen a recently closed case for this asset, or create one."""
        known = one(
            c,
            """SELECT w.reference FROM case_control k
            JOIN work w ON (w.tenant_id,w.id)=(k.tenant_id,k.scope)
            WHERE k.tenant_id=%s AND k.asset=%s AND k.rule=%s
            AND k.closed_at>clock_timestamp()-%s ORDER BY k.closed_at DESC LIMIT 1""",
            self.tid,
            asset,
            rule.name,
            rule.reopen,
        )
        if known:
            case = self._case(c, known["reference"])
            c.execute(
                """UPDATE case_control SET closed_at=NULL,revision_limit=%s
                WHERE tenant_id=%s AND scope=%s""",
                (case["version"] + rule.max_revisions, self.tid, case["id"]),
            )
            self._state(c, case, "open", "reopened")
            return case
        reference = "case-" + uuid4().hex
        # The asset's registered owner is accountable for the case.
        scope = one(
            c,
            """INSERT INTO work(tenant_id,reference,owner,state)
            SELECT tenant_id,%s,owner,'open' FROM assets WHERE tenant_id=%s AND id=%s
            RETURNING id""",
            reference,
            self.tid,
            asset,
        )["id"]
        c.execute(
            "INSERT INTO cases(tenant_id,scope,category,priority) VALUES(%s,%s,%s,%s)",
            (self.tid, scope, rule.name, str(rule.priority)),
        )
        c.execute(
            """INSERT INTO case_control(tenant_id,scope,asset,rule,revision_limit)
            VALUES(%s,%s,%s,%s,%s)""",
            (
                self.tid,
                scope,
                asset,
                rule.name,
                rule.max_revisions,
            ),
        )
        self._log(c, "opened")
        return self._case(c, reference)

    def _attach(self, c, rule, case, low, top, floor=0, since=None):
        """Link trigger events, and context events close to any trigger event."""
        c.execute(
            """WITH fresh AS MATERIALIZED (
              SELECT * FROM (SELECT * FROM events WHERE tenant_id=%(tid)s
                AND seq>%(low)s AND seq<=%(top)s OFFSET 0) v
              WHERE asset=%(asset)s
              AND (%(since)s::timestamptz IS NULL OR observed_at>=%(since)s)
              UNION ALL
              -- Earlier events of a new burst. One extra row shows that more exist.
              SELECT h.* FROM unnest(%(trigger)s::text[]||%(context)s::text[]) k(kind),
              LATERAL (SELECT * FROM events WHERE tenant_id=%(tid)s AND asset=%(asset)s
                AND kind=k.kind AND observed_at>=%(since)s
                AND seq>%(floor)s AND seq<=%(low)s
                ORDER BY observed_at DESC,seq DESC LIMIT %(limit)s+1) h
            ), near AS MATERIALIZED (
              -- Row security keeps computed bounds out of an index scan.
              SELECT *,observed_at-%(window)s AS low,observed_at+%(window)s AS high
              FROM fresh
            ), matched AS (
              SELECT e.id,i.observed_at,row_number() OVER (
                PARTITION BY i.kind ORDER BY i.observed_at DESC,i.seq DESC) AS nth
              FROM near i, LATERAL (SELECT id,retain_until FROM evidence
                WHERE tenant_id=%(tid)s AND event=i.id OFFSET 0) e
              WHERE i.observed_at>clock_timestamp()-%(lookback)s
              AND e.retain_until>clock_timestamp()
              AND (i.kind=ANY(%(trigger)s) OR (i.kind=ANY(%(context)s) AND EXISTS (
                SELECT 1 FROM events n WHERE n.tenant_id=%(tid)s AND n.asset=%(asset)s
                AND n.kind=ANY(%(trigger)s) AND n.observed_at BETWEEN i.low AND i.high)))
            ), added AS (
              INSERT INTO case_inbox(tenant_id,scope,evidence_id)
              SELECT %(tid)s,%(scope)s,id FROM matched
              ORDER BY nth,observed_at DESC LIMIT %(limit)s
              ON CONFLICT DO NOTHING RETURNING 1
            ) SELECT (SELECT count(*) FROM matched) AS matched,
              (SELECT count(*) FROM added) AS added""",
            {
                "tid": self.tid,
                "scope": case["id"],
                "asset": case["asset"],
                "low": low,
                "floor": floor,
                "top": top,
                "since": since,
                "trigger": list(rule.trigger),
                "context": list(rule.context),
                "window": rule.window,
                "lookback": rule.lookback,
                "limit": MAX_EVIDENCE,
            },
        )
        row = c.fetchone()
        if row["added"]:
            self._log(c, "evidence_attached")
        if skipped := row["matched"] - row["added"]:
            c.execute(
                "UPDATE case_control SET skipped=skipped+%s WHERE tenant_id=%s AND scope=%s",
                (skipped, self.tid, case["id"]),
            )
            self._log(c, "evidence_capped")

    def _snapshot(self, c, case, reason, actor=None):
        """Fix usable evidence as the next revision. Newest first within each kind."""
        # Taking kinds in turn keeps one success visible among thousands of failures.
        c.execute(
            """SELECT e.id,e.object_ref,e.digest FROM case_inbox b
            JOIN evidence e ON (e.tenant_id,e.id)=(b.tenant_id,b.evidence_id)
            JOIN events i ON (i.tenant_id,i.id)=(e.tenant_id,e.event)
            WHERE b.tenant_id=%s AND b.scope=%s AND b.withdrawn_at IS NULL
            AND e.retain_until>clock_timestamp()
            ORDER BY row_number() OVER (PARTITION BY i.kind ORDER BY i.observed_at DESC,e.id),
              i.observed_at DESC LIMIT %s""",
            (self.tid, case["id"], MAX_EVIDENCE),
        )
        rows = c.fetchall()
        version = case["version"] + 1
        content = "|".join(
            [case["reference"], str(version)]
            + sorted(r["object_ref"] + ":" + r["digest"] for r in rows)
        )
        rev = one(
            c,
            """INSERT INTO revisions(tenant_id,scope,version,snapshot_ref)
            VALUES(%s,%s,%s,%s) RETURNING id,version,snapshot_ref""",
            self.tid,
            case["id"],
            version,
            "snap-" + hashlib.sha256(content.encode()).hexdigest(),
        )
        c.execute(
            """INSERT INTO case_evidence(tenant_id,rev,evidence_id)
            SELECT %s,%s,unnest(%s::uuid[])""",
            (self.tid, rev["id"], [r["id"] for r in rows]),
        )
        c.execute(
            """UPDATE case_inbox SET rev=%s WHERE tenant_id=%s AND scope=%s
            AND rev IS NULL AND withdrawn_at IS NULL""",
            (rev["id"], self.tid, case["id"]),
        )
        case["version"] = version
        self._log(c, "revision_" + reason, actor)
        return rev

    def _message(self, reference, version, job, rule, deadline):
        message = IO["C0"][0].model_validate(
            {
                "schema": "mutex_ai.v1",
                "skill": AGENTS["C0"]["skill"],
                "jobId": job,
                "scopeRef": reference,
                "revision": version,
                "kind": "case",
                "payload": {"caseRef": reference, "trigger": rule},
                "deadline": deadline.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            }
        )
        body = message.model_dump_json(by_alias=True)
        return message, hashlib.sha256(body.encode()).hexdigest()

    def _admit(self, c, case, rev, rule):
        """Create the C0 task, session, grant and queue entry together, or none."""
        c.execute(
            """SELECT e.object_ref FROM case_evidence x
            JOIN evidence e ON (e.tenant_id,e.id)=(x.tenant_id,x.evidence_id)
            WHERE x.tenant_id=%s AND x.rev=%s""",
            (self.tid, rev["id"]),
        )
        evidence = [r["object_ref"] for r in c.fetchall()]
        if not evidence:
            return False
        reference, version = case["reference"], rev["version"]
        job = f"{reference}:r{version}"
        deadline = one(
            c, "SELECT clock_timestamp()+%s*interval '1 second' AS t", self.deadline
        )["t"]
        _, digest = self._message(reference, version, job, rule.name, deadline)
        try:
            with c.connection.transaction():
                task = one(
                    c,
                    """INSERT INTO tasks(tenant_id,rev,receiver,initiator,job_key,
                    request_digest,endpoint_key,card_digest,deadline,status)
                    SELECT %s,%s,id,%s,%s,%s,%s,%s,%s,'submitted' FROM agents
                    WHERE tenant_id=%s AND code='C0' RETURNING id,receiver""",
                    self.tid,
                    rev["id"],
                    self.actor,
                    job,
                    digest,
                    self.target.endpoint_key,
                    self.target.card_digest,
                    deadline,
                    self.tid,
                )
                c.execute(
                    """INSERT INTO sessions(tenant_id,task,agent,adk_session,expires_at)
                    VALUES(%s,%s,%s,%s,%s)""",
                    (self.tid, task["id"], task["receiver"], uuid4().hex, deadline),
                )
                resources = {
                    reference,
                    rule.name,
                    rev["snapshot_ref"],
                    job + ":checkpoint",
                    str(case["asset"]),
                    *evidence,
                }
                if not self.policy._issue(
                    c,
                    self.actor,
                    task["id"],
                    sorted(AGENTS["C0"]["tools"]),
                    sorted(resources),
                    Limits(),
                    SHARED,
                    ttl=self.deadline,
                ) or not self.supervisor._enqueue(c, task["id"], rule.priority):
                    raise Conflict("admission denied")
        except Conflict:
            # The savepoint removed the task. The next tick tries again.
            self._log(c, "admission_denied")
            return False
        self._state(c, case, "investigating", "admitted")
        return True
