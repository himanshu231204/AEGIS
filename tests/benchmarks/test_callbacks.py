"""Opt-in PostgreSQL benchmark. Run via unittest against a disposable cluster."""

import asyncio
import math
import os
import time
import unittest
from types import SimpleNamespace
from uuid import uuid4

from mutex_ai.contracts.models import AGENTS
from mutex_ai.policy import Limits
from mutex_ai.safety import Controls
from tests.support.worker import WorkerCase


def p95(samples):
    return round(sorted(samples)[math.ceil(0.95 * len(samples)) - 1] * 1000, 2)


@unittest.skipUnless(
    os.getenv("MUTEX_AI_BENCHMARK") == "1", "opt in with MUTEX_AI_BENCHMARK=1"
)
class CallbackBenchmark(WorkerCase):
    def prepare(self):
        work = self.insert(
            "work(tenant_id,reference,owner,state) VALUES(%s,%s,%s,'open')",
            uuid4().hex,
            self.worker,
        )
        self.rev = self.insert(
            "revisions(tenant_id,scope,version,snapshot_ref) VALUES(%s,%s,1,'snap')",
            work,
        )
        case = []
        parent = None
        for role in ("C0", "B0", "B1"):
            parent = self.job(role, parent, shared=Limits(runs=3))
            lease = self.bot.claim([role])
            self.assertEqual(lease.task, parent)
            app = role.lower() + "_" + AGENTS[role]["name"].lower().replace(" ", "_")
            session = self.db.execute(
                "SELECT adk_session FROM sessions WHERE task=%s", (parent,)
            ).fetchone()[0]
            ctx = SimpleNamespace(
                session=SimpleNamespace(id=session, user_id="worker", app_name=app),
                invocation_id=uuid4().hex,
            )
            ctl = Controls(
                role,
                "operations",
                app,
                self.bot.authority(lease),
                None,
                None,
                frozenset(AGENTS[role]["tools"]),
                frozenset(),
            )
            case.append((lease, ctl, ctx))
        return case

    def test_callback_cost(self):
        self.setup_zone()
        self.db.execute("UPDATE scheduler_limits SET worker_slots=12")
        for width in (1, 4):
            checks = []
            spans = []

            async def run(case, checks=checks, spans=spans):
                start = time.perf_counter()
                for lease, ctl, ctx in case:
                    stages = ["input", "run", "agent", "event"]
                    if lease.role == "B1":
                        stages += [
                            "model.request",
                            "model.result",
                            "tool.request",
                            "tool.result",
                            "event",
                            "model.request",
                            "model.result",
                            "event",
                        ]
                    for stage in stages + ["agent.finished", "run.finished"]:
                        before = time.perf_counter()
                        await ctl.check(
                            ctx,
                            stage,
                            {
                                "model": "openai/ops.analysis",
                                "tool": "identity.read",
                                "text": "x" * 1024,
                            },
                        )
                        checks.append(time.perf_counter() - before)
                spans.append(time.perf_counter() - start)

            async def batch(cases, run=run):
                async with asyncio.timeout(60):
                    await asyncio.gather(*(run(c) for c in cases))

            before = self.db.execute(
                "SELECT count(*) FROM audit WHERE action LIKE 'hook.%'"
            ).fetchone()[0]
            for _ in range(10):
                cases = [self.prepare() for _ in range(width)]
                asyncio.run(batch(cases))
                for case in cases:
                    for lease, _, _ in reversed(case):
                        self.assertTrue(self.bot.finish(lease, "result"))
            count = (
                self.db.execute(
                    "SELECT count(*) FROM audit WHERE action LIKE 'hook.%'"
                ).fetchone()[0]
                - before
            )
            self.assertEqual(count, len(checks))
            self.assertEqual(count, width * 10 * 26)
            print(
                f"concurrency={width} samples={count} callback_p95_ms={p95(checks)} callback_max_ms={max(checks) * 1000:.2f} case_p95_ms={p95(spans)} case_max_ms={max(spans) * 1000:.2f}",
                flush=True,
            )
