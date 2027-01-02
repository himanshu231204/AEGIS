import asyncio
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from test_policy import DatabaseCase

from aegis_runtime.policy import Limits
from aegis_runtime.safety import Subject
from aegis_runtime.supervisor import Supervisor
from contracts.models import AGENTS


class WorkerCase(DatabaseCase):
    def setup_zone(self, zone="operations"):
        (
            self.db,
            self.tid,
            self.policy,
            self.insert,
            admin,
            self.worker,
            self.roles,
            self.rev,
            self.agents,
            *_,
        ) = self.database(zone)
        self.admin = admin
        self.ops = Supervisor(self.policy, admin)
        self.bot = Supervisor(self.policy, self.worker)
        self.db.execute(
            "INSERT INTO scheduler_limits(tenant_id,lease_seconds) VALUES(%s,3)",
            (self.tid,),
        )
        self.db.execute(
            "UPDATE roles SET permissions=permissions||%s WHERE name=%s",
            (["scheduler.submit", "scheduler.recover", "scheduler.cancel"], str(admin)),
        )
        self.db.execute(
            "UPDATE roles SET permissions=permissions||%s WHERE name=%s",
            (["worker:" + k for k in self.roles], str(self.worker)),
        )

    def job(self, role="C0", parent=None, priority=0, resources=(), shared=None):
        caller = next((k for k in self.roles if role in AGENTS[k]["delegates"]), None)
        key = uuid4().hex
        task = self.insert(
            """tasks(tenant_id,rev,receiver,caller,parent,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status)
           VALUES(%s,%s,%s,%s,%s,%s,%s,'digest','endpoint','card',now()+interval '2 minutes','submitted')""",
            self.rev,
            self.agents[role],
            self.agents.get(caller),
            parent,
            self.worker,
            key,
        )
        self.insert(
            "sessions(tenant_id,task,agent,adk_session,expires_at) VALUES(%s,%s,%s,%s,now()+interval '2 minutes')",
            task,
            self.agents[role],
            key,
        )
        grant = self.policy.issue(
            self.admin,
            task,
            AGENTS[role]["tools"],
            resources,
            Limits(),
            shared or Limits(),
        )
        self.assertTrue(grant)
        self.assertTrue(self.ops.enqueue(task, priority))
        self.assertFalse(self.ops.enqueue(task, priority))
        return task

    def expire(self, task):
        self.db.execute(
            "UPDATE execution_queue SET lease_until=now()-interval '1 second' WHERE task=%s",
            (task,),
        )

    def state(self, task):
        return self.db.execute(
            "SELECT state FROM execution_queue WHERE task=%s", (task,)
        ).fetchone()[0]


class SupervisorTests(WorkerCase):
    def supersede(self):
        self.db.execute(
            """INSERT INTO revisions(tenant_id,scope,version,snapshot_ref)
            SELECT tenant_id,scope,version+1,'next' FROM revisions WHERE id=%s""",
            (self.rev,),
        )

    def test_coordinators_leave_slots_for_children(self):
        self.setup_zone()
        roles = ["C0", "B0", "B1"]
        roots = [self.job(shared=Limits(runs=20)) for _ in range(4)]
        held = [lease for _ in roots if (lease := self.bot.claim(roles))]
        self.assertEqual(len(held), 2)
        child = self.job("B0", held[0].task)
        self.assertEqual(self.bot.claim(roles).task, child)
        leaf = self.job("B1", child)
        lease = self.bot.claim(roles)
        self.assertEqual(lease.task, leaf)
        self.assertIsNone(self.bot.claim(roles))
        self.assertTrue(self.bot.finish(lease, "result"))

    def test_dedicated_worker_uses_all_its_slots(self):
        self.setup_zone()
        self.db.execute(
            """UPDATE roles SET permissions=ARRAY(
                SELECT p FROM unnest(permissions) p
                WHERE p NOT LIKE 'worker:%%' OR p='worker:C0') WHERE name=%s""",
            (str(self.worker),),
        )
        for _ in range(4):
            self.job(shared=Limits(runs=20))
        self.assertTrue(all([self.bot.claim(["C0"]) for _ in range(4)]))

    def test_tenant_reserve_and_capacity(self):
        self.setup_zone()
        self.db.execute(
            "UPDATE scheduler_limits SET tenant_slots=3,worker_slots=20,role_slots=20"
        )
        first = self.job()
        self.job()
        self.assertEqual(self.bot.claim(["C0"]).task, first)
        self.assertIsNone(self.bot.claim(["C0"]))
        self.db.execute("UPDATE scheduler_limits SET tenant_slots=2")
        with self.assertRaisesRegex(ValueError, "tenant_slots"):
            self.job()

    def run_b1(self, *calls, during=None):
        """Drive a guarded B1 App with the real policy service and a scripted model."""
        from google.adk.agents import LlmAgent
        from google.adk.sessions import InMemorySessionService
        from google.genai import types
        from test_safety import ScriptedModel

        from aegis_runtime.factory import create, guarded_runner

        self.setup_zone()
        root = self.job(resources=["a"], shared=Limits(models=20, attempts=20))
        lead = self.job("B0", root, resources=["a"])
        task = self.job("B1", lead, resources=["a"])
        authority = self.bot.authority(self.bot.claim(["B1"]))
        session_id = self.db.execute(
            "SELECT adk_session FROM sessions WHERE task=%s", (task,)
        ).fetchone()[0]
        executed = []

        async def asset_read(assetRef: str, limit: int, cursor: str | None = None):
            """Read sample metadata."""
            executed.append(assetRef)
            return {
                "evidenceRefs": [],
                "observations": [],
                "freshness": "fresh",
                "asOf": None,
                "nextCursor": None,
            }

        def build(role, text, route):
            return LlmAgent(
                name=role,
                instruction=text,
                model=ScriptedModel(model=route, calls=list(calls)),
                tools=[asset_read],
            )

        async def execute():
            app = await create(
                "B1", zone="operations", builder=build, authority=authority
            )
            sessions = InMemorySessionService()
            await sessions.create_session(
                app_name=app.name, user_id="worker", session_id=session_id
            )
            runner = guarded_runner(app, sessions)
            try:
                async for event in runner.run_async(
                    user_id="worker",
                    session_id=session_id,
                    new_message=types.Content(
                        role="user", parts=[types.Part(text="investigate")]
                    ),
                ):
                    if during and event.get_function_responses():
                        during(task)
            finally:
                await runner.close()

        try:
            asyncio.run(execute())
            return executed, None
        except RuntimeError as error:
            return executed, error

    def test_out_of_scope_call_recovers_under_real_policy(self):
        good = {"assetRef": "a", "limit": 1, "cursor": None}
        executed, error = self.run_b1(
            ("asset_read", {**good, "assetRef": "outside"}), ("asset_read", good)
        )
        self.assertIsNone(error)
        self.assertEqual(executed, ["a"])
        self.assertEqual(
            self.db.execute(
                "SELECT count(*) FROM audit WHERE details_ref='resource'"
            ).fetchone()[0],
            1,
        )

    def test_revocation_still_ends_the_run(self):
        good = ("asset_read", {"assetRef": "a", "limit": 1, "cursor": None})
        with self.assertLogs(level="ERROR"):
            executed, error = self.run_b1(
                good, good, during=lambda task: self.policy.stop(self.admin, task=task)
            )
        self.assertIsNotNone(error)
        self.assertEqual(executed, ["a"])

    def test_every_attempt_can_run(self):
        self.setup_zone()
        attempts = self.db.execute(
            "SELECT max_attempts FROM scheduler_limits"
        ).fetchone()[0]
        self.assertEqual(Limits().runs, attempts)
        task = self.job()
        session = self.db.execute("SELECT adk_session FROM sessions").fetchone()[0]
        who = Subject("operations", "C0", "c0_commander", "worker", session, "i")
        for _ in range(attempts):
            authority = self.bot.authority(self.bot.claim(["C0"]))
            self.assertTrue(authority.decide("run", {}, who))
            self.expire(task)
        self.assertIsNone(self.bot.claim(["C0"]))

    def test_started_work_survives_a_new_revision(self):
        self.setup_zone()
        root = self.job(priority=9, shared=Limits(runs=20))
        waiting = self.job()
        lease = self.bot.claim(["C0"])
        self.assertEqual(lease.task, root)
        self.supersede()
        self.assertTrue(self.bot.heartbeat(lease))
        child = self.job("B0", root)
        self.assertTrue(self.bot.finish(self.bot.claim(["B0"]), "assessment"))
        self.assertEqual(self.state(child), "completed")
        # A crash does not lose the pinned revision.
        self.expire(root)
        retry = self.bot.claim(["C0"])
        self.assertEqual((retry.task, retry.fence), (root, 2))
        self.assertTrue(self.bot.finish(retry, "summary"))
        # Work that had not started is refused.
        self.assertIsNone(self.bot.claim(["C0"]))
        self.assertEqual(self.state(waiting), "canceled")

    def profile(self, zone):
        self.setup_zone(zone)
        jobs = {}
        leases = []
        self.db.execute(
            "UPDATE scheduler_limits SET tenant_slots=20,worker_slots=20,sibling_slots=4"
        )
        for code in self.roles:
            parent = next(
                (k for k in self.roles if code in AGENTS[k]["delegates"]), None
            )
            task = self.job(code, jobs.get(parent))
            jobs[code] = task
            lease = self.bot.claim([code])
            self.assertEqual(lease.task, task)
            self.assertTrue(self.bot.heartbeat(lease))
            self.assertTrue(asyncio.run(self.bot.authority(lease).ready(zone, code)))
            if AGENTS[code]["delegates"]:
                leases.append(lease)
                continue
            self.assertTrue(self.bot.finish(lease, "output"))
            self.assertFalse(self.bot.finish(lease, "duplicate"))
            self.assertFalse(self.ops.enqueue(task))
        for lease in reversed(leases):
            self.assertTrue(self.bot.finish(lease, "coordinator"))

    def test_operations_roles(self):
        self.profile("operations")

    def test_lab_roles(self):
        self.profile("lab")

    def test_race_recovery_and_fencing(self):
        self.setup_zone()
        task = self.job()
        with ThreadPoolExecutor(max_workers=8) as pool:
            leases = list(
                filter(None, pool.map(lambda _: self.bot.claim(["C0"]), range(16)))
            )
        self.assertEqual(len(leases), 1)
        old = leases[0]
        self.assertTrue(self.bot.reserve(old, "checkpoint"))
        self.assertTrue(self.bot.receipt(old, "checkpoint", "receipt1"))
        self.expire(task)
        new = self.bot.claim(["C0"])
        self.assertEqual(new.fence, 2)
        self.assertFalse(self.bot.heartbeat(old))
        self.assertFalse(asyncio.run(self.bot.authority(old).ready("operations", "C0")))
        self.assertFalse(self.bot.finish(old, "late"))
        self.assertFalse(self.bot.reserve(new, "checkpoint"))
        self.assertTrue(self.bot.finish(new, "valid"))
        self.assertIsNone(self.bot.claim(["C0"]))

    def test_unconfirmed_effect_and_exhaustion(self):
        self.setup_zone()
        task = self.job()
        lease = self.bot.claim(["C0"])
        self.assertTrue(self.bot.reserve(lease, "effect1"))
        self.assertFalse(self.bot.reserve(lease, "effect1"))
        self.expire(task)
        self.assertEqual(self.ops.sweep(), 1)
        self.assertEqual(self.state(task), "failed")
        task = self.job()
        for i in range(3):
            self.assertEqual(self.bot.claim(["C0"]).fence, i + 1)
            self.expire(task)
        self.assertIsNone(self.bot.claim(["C0"]))
        self.assertEqual(self.state(task), "failed")

    def test_priority_limits_and_tree(self):
        self.setup_zone()
        low = self.job()
        high = self.job(priority=9)
        self.db.execute("UPDATE scheduler_limits SET role_slots=1")
        root = self.bot.claim(["C0"])
        self.assertEqual(root.task, high)
        self.assertIsNone(self.bot.claim(["C0"]))
        b = self.job("B0", high)
        self.db.execute("UPDATE scheduler_limits SET tenant_slots=1")
        self.assertIsNone(self.bot.claim(["B0"]))
        self.db.execute("UPDATE scheduler_limits SET tenant_slots=6,worker_slots=1")
        self.assertIsNone(self.bot.claim(["B0"]))
        self.db.execute("UPDATE scheduler_limits SET worker_slots=6,sibling_slots=1")
        child = self.bot.claim(["B0"])
        self.job("B1", b)
        self.job("B2", b)
        self.assertIsNotNone(self.bot.claim(["B1"]))
        self.assertIsNone(self.bot.claim(["B2"]))
        with self.assertRaises(PermissionError):
            self.bot.cancel(high)
        self.assertEqual(self.ops.cancel(high), 4)
        self.assertEqual(self.ops.cancel(high), 0)
        self.assertFalse(self.bot.heartbeat(child))
        self.assertEqual(self.bot.claim(["C0"]).task, low)

    def test_live_cancellation(self):
        self.setup_zone()
        task = self.job()

        async def exercise():
            started = asyncio.Event()
            stopped = asyncio.Event()

            async def handler(lease, auth):
                started.set()
                try:
                    await asyncio.sleep(20)
                finally:
                    stopped.set()

            job = asyncio.create_task(self.bot.run_once(["C0"], handler))
            await asyncio.wait_for(started.wait(), 3)
            await asyncio.sleep(1.25)
            self.assertTrue(
                self.db.execute(
                    "SELECT heartbeat_at>enqueued_at+interval '0.8 second' FROM execution_queue WHERE task=%s",
                    (task,),
                ).fetchone()[0]
            )
            await asyncio.to_thread(self.ops.cancel, task)
            self.assertFalse(await asyncio.wait_for(job, 4))
            self.assertTrue(stopped.is_set())

        asyncio.run(exercise())

    def test_process_crash(self):
        import subprocess
        import sys
        import time

        self.setup_zone()
        task = self.job()
        child = """
import os,sys
from psycopg_pool import ConnectionPool
from aegis_runtime.supervisor import Supervisor,Policy
pool=ConnectionPool(sys.stdin.read(),kwargs={"options":"-c role="+sys.argv[1]})
worker=Supervisor(Policy(pool,"operations",sys.argv[2]),sys.argv[3])
assert worker.claim(["C0"]).fence==1
os._exit(42)
"""
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                child,
                self.db.info.dbname,
                str(self.tid),
                str(self.worker),
            ],
            check=False,
            input=self.policy.pool.conninfo,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 42)
        self.assertIsNone(self.bot.claim(["C0"]))
        time.sleep(3.1)
        lease = self.bot.claim(["C0"])
        self.assertEqual((lease.task, lease.fence), (task, 2))
        self.assertTrue(self.bot.finish(lease, "recovered"))

    def test_policy_stop(self):
        self.setup_zone()
        task = self.job()
        lease = self.bot.claim(["C0"])
        self.assertFalse(
            asyncio.run(self.policy.bind(task, lease.grant).ready("operations", "C0"))
        )
        self.assertTrue(self.policy.stop(self.admin, task=task))
        self.assertFalse(self.bot.heartbeat(lease))
        self.assertEqual(self.state(task), "canceled")

    def test_guarded_worker_loop(self):
        from google.adk.workflow import Workflow

        self.setup_zone()
        first = self.job(priority=9)
        second = self.job()
        stop = asyncio.Event()

        def build(role, text, route):
            def noop(node_input: str):
                return node_input

            return Workflow(name=role, edges=[("START", noop)])

        async def execute(app, lease, authority):
            self.assertTrue(await authority.ready("operations", "C0"))
            self.assertEqual(app.root_agent.name, "C0")
            if lease.task == first:
                raise RuntimeError("test handler failure")
            stop.set()
            return "result"

        async def exercise():
            handler = self.bot.adk_handler(build, execute)
            await asyncio.wait_for(self.bot.serve(["C0"], handler, stop), 5)

        with self.assertLogs("aegis_runtime.supervisor", level="ERROR"):
            asyncio.run(exercise())
        self.assertEqual(self.state(first), "failed")
        self.assertEqual(self.state(second), "completed")
