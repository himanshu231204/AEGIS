"""PostgreSQL worker coordination for trusted mutex-ai services."""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from uuid import UUID

from .contracts.models import AGENTS
from .policy import Policy, live, one, permitted, record, task_row

LOG = logging.getLogger(__name__)


def opaque(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value
    ):
        raise ValueError("expected opaque reference")
    return value


def depth(role, counts=lambda code: True):
    """Slots that must stay free for descendants while this role waits on them."""
    return max(
        (counts(k) + depth(k, counts) for k in AGENTS[role]["delegates"]), default=0
    )


@dataclass(frozen=True)
class Lease:
    task: UUID
    role: str
    worker: UUID
    fence: int
    seconds: int
    key: UUID = field(repr=False)
    grant: UUID = field(repr=False)


class Supervisor:
    """One tenant, one zone and one authenticated service principal per instance."""

    def __init__(self, policy: Policy, principal):
        self.policy = policy
        self.tid = policy.tenant
        self.actor = UUID(str(principal))

    def _require(self, c, permission):
        if not permitted(c, self.actor, permission):
            raise PermissionError("supervisor permission denied")

    def _limits(self, c):
        limits = one(
            c, "SELECT * FROM scheduler_limits WHERE tenant_id=%s FOR SHARE", self.tid
        )
        if not limits:
            raise PermissionError("scheduler not provisioned")
        return limits

    def _grant(self, c, t):
        if not live(c, self.tid, t, self.policy.zone):
            return None
        return one(
            c,
            """SELECT g.id,least(g.expires_at,%s::timestamptz,%s::timestamptz) AS deadline
            FROM execution_grants g CROSS JOIN deployment_switch d
            WHERE g.tenant_id=%s AND g.task=%s AND g.revoked_at IS NULL
              AND NOT d.paused AND g.epoch=d.epoch
              AND least(g.expires_at,%s::timestamptz,%s::timestamptz)>clock_timestamp()
              FOR SHARE OF d""",
            t["deadline"],
            t["session_end"],
            self.tid,
            t["id"],
            t["deadline"],
            t["session_end"],
        )

    def _log(self, c, task, reason):
        record(c, self.tid, self.actor, task, "supervisor", reason)

    def enqueue(self, task, priority=0):
        if type(priority) is not int or not 0 <= priority <= 9:
            raise ValueError("priority")
        task = UUID(str(task))
        with self.policy.tx() as c:
            return self._enqueue(c, task, priority)

    def _enqueue(self, c, task, priority):
        self._require(c, "scheduler.submit")
        limits = self._limits(c)
        t = task_row(c, self.tid, task)
        if not self._grant(c, t):
            return False
        if limits["tenant_slots"] <= depth(t["code"]):
            raise ValueError("tenant_slots cannot hold the delegation chain")
        row = one(
            c,
            """INSERT INTO execution_queue(tenant_id,task,priority)
            VALUES(%s,%s,%s) ON CONFLICT DO NOTHING RETURNING task""",
            self.tid,
            task,
            priority,
        )
        if row:
            self._log(c, task, "enqueued")
        return bool(row)

    def _end(self, c, task, state, reason, result=None):
        c.execute(
            """UPDATE execution_queue SET state=%s,lease_until=NULL,lease_key=NULL,result_ref=%s
          WHERE tenant_id=%s AND task=%s AND state IN ('pending','leased')""",
            (state, result, self.tid, task),
        )
        c.execute(
            """UPDATE tasks SET status=%s WHERE tenant_id=%s AND id=%s
          AND status IN ('working','submitted','queued','input-required','auth-required')""",
            (state, self.tid, task),
        )
        self._log(c, task, reason)

    def cancel(self, task):
        task = UUID(str(task))
        with self.policy.tx() as c:
            return self._cancel_tree(c, task)

    def _cancel_tree(self, c, task):
        self._require(c, "scheduler.cancel")
        c.execute(
            """WITH RECURSIVE tree(id) AS (
          SELECT id FROM tasks WHERE tenant_id=%s AND id=%s
          UNION SELECT t.id FROM tasks t JOIN tree ON t.parent=tree.id WHERE t.tenant_id=%s
        ) SELECT id FROM tasks WHERE tenant_id=%s AND id IN (SELECT id FROM tree)
          AND status NOT IN ('completed','failed','canceled','rejected') FOR UPDATE""",
            (self.tid, task, self.tid, self.tid),
        )
        rows = c.fetchall()
        for row in rows:
            self._end(c, row["id"], "canceled", "cancel_requested")
        return len(rows)

    def _uncertain(self, c, task):
        return one(
            c,
            "SELECT 1 FROM execution_effects WHERE tenant_id=%s AND task=%s AND receipt_ref IS NULL",
            self.tid,
            task,
        )

    def _sweep(self, c, limits):
        c.execute(
            """SELECT task,fence
          FROM execution_queue WHERE tenant_id=%s AND state IN ('pending','leased')
          AND (lease_until<=clock_timestamp() OR task IN
            (SELECT task FROM execution_grants WHERE tenant_id=%s AND
              (revoked_at IS NOT NULL OR expires_at<=clock_timestamp())))
          ORDER BY lease_until NULLS LAST LIMIT 64 FOR UPDATE""",
            (self.tid, self.tid),
        )
        count = 0
        for q in c.fetchall():
            task = q["task"]
            if not self._grant(c, task_row(c, self.tid, task)):
                self._end(c, task, "canceled", "inactive")
            elif self._uncertain(c, task):
                self._end(c, task, "failed", "reconcile_effect")
            elif q["fence"] >= limits["max_attempts"]:
                self._end(c, task, "failed", "attempts_exhausted")
            else:
                c.execute(
                    """UPDATE execution_queue SET state='pending',lease_key=NULL,lease_until=NULL,
                    enqueued_at=clock_timestamp() WHERE tenant_id=%s AND task=%s""",
                    (self.tid, task),
                )
                self._log(c, task, "lease_expired")
            count += 1
        return count

    def sweep(self):
        with self.policy.tx() as c:
            self._require(c, "scheduler.recover")
            return self._sweep(c, self._limits(c))

    def claim(self, roles):
        roles = sorted(set(roles))
        if not roles or any(
            k not in AGENTS or AGENTS[k]["zone"] != self.policy.zone for k in roles
        ):
            raise ValueError("wrong worker profile")
        with self.policy.tx() as c:
            for k in roles:
                self._require(c, "worker:" + k)
            limits = self._limits(c)
            self._sweep(c, limits)
            held = {k for k in AGENTS if permitted(c, self.actor, "worker:" + k)}
            c.execute(
                """WITH active AS MATERIALIZED (
                SELECT q.worker,t.receiver,t.parent FROM execution_queue q
                JOIN tasks t ON (q.tenant_id,q.task)=(t.tenant_id,t.id)
                WHERE q.tenant_id=%s AND q.state='leased')
              SELECT q.task FROM execution_queue q
              JOIN tasks t ON (q.tenant_id,q.task)=(t.tenant_id,t.id)
              JOIN agents a ON (a.tenant_id,a.id)=(t.tenant_id,t.receiver)
              JOIN unnest(%s::text[],%s::int[],%s::int[])
                AS r(code,tenant_reserve,worker_reserve) ON r.code=a.code
              WHERE q.tenant_id=%s AND q.state='pending'
                AND (SELECT count(*) FROM active)+r.tenant_reserve<%s
                AND (SELECT count(*) FROM active WHERE worker=%s)+r.worker_reserve<%s
                AND (SELECT count(*) FROM active WHERE receiver=t.receiver)<%s
                AND (t.parent IS NULL OR (SELECT count(*) FROM active WHERE parent=t.parent)<%s)
              ORDER BY q.priority DESC,q.enqueued_at,q.task LIMIT 16 FOR UPDATE OF q""",
                (
                    self.tid,
                    roles,
                    [depth(k) for k in roles],
                    [depth(k, held.__contains__) for k in roles],
                    self.tid,
                    limits["tenant_slots"],
                    self.actor,
                    limits["worker_slots"],
                    limits["role_slots"],
                    limits["sibling_slots"],
                ),
            )
            for row in c.fetchall():
                task = row["task"]
                t = task_row(c, self.tid, task)
                grant = self._grant(c, t)
                if not grant:
                    self._end(c, task, "canceled", "inactive")
                    continue
                seconds = limits["lease_seconds"]
                lease = one(
                    c,
                    """UPDATE execution_queue SET state='leased',worker=%s,fence=fence+1,
                    lease_key=gen_random_uuid(),heartbeat_at=clock_timestamp(),
                    lease_until=least(%s::timestamptz,clock_timestamp()+%s*interval '1 second')
                    WHERE tenant_id=%s AND task=%s RETURNING fence,lease_key""",
                    self.actor,
                    grant["deadline"],
                    seconds,
                    self.tid,
                    task,
                )
                c.execute(
                    "UPDATE tasks SET status='working' WHERE tenant_id=%s AND id=%s",
                    (self.tid, task),
                )
                if lease["fence"] > 1:
                    # An old MCP bearer must never acquire the replacement's authority.
                    c.execute(
                        "UPDATE execution_grants SET tool_token=gen_random_uuid() WHERE tenant_id=%s AND task=%s",
                        (self.tid, task),
                    )
                self._log(c, task, "claimed")
                return Lease(
                    task,
                    t["code"],
                    self.actor,
                    lease["fence"],
                    seconds,
                    lease["lease_key"],
                    grant["id"],
                )
        return None

    def _current(self, c, lease):
        if lease.worker != self.actor:
            return None
        row = one(
            c,
            """SELECT 1 FROM execution_queue WHERE tenant_id=%s AND task=%s
          AND worker=%s AND fence=%s AND lease_key=%s AND state='leased'
          AND lease_until>clock_timestamp() FOR UPDATE""",
            self.tid,
            lease.task,
            self.actor,
            lease.fence,
            lease.key,
        )
        if not row:
            return None
        t = task_row(c, self.tid, lease.task)
        g = self._grant(c, t)
        if not g or not permitted(c, self.actor, "worker:" + t["code"]):
            self._end(c, lease.task, "canceled", "permission_lost")
            return None
        if g["id"] != lease.grant or lease.role != t["code"]:
            return None
        if not one(
            c,
            "SELECT 1 FROM execution_queue WHERE tenant_id=%s AND task=%s AND lease_until>clock_timestamp()",
            self.tid,
            lease.task,
        ):
            return None
        return g

    def heartbeat(self, lease):
        with self.policy.tx() as c:
            g = self._current(c, lease)
            if not g:
                return False
            c.execute(
                """UPDATE execution_queue SET heartbeat_at=clock_timestamp(),
              lease_until=least(%s::timestamptz,clock_timestamp()+%s*interval '1 second')
              WHERE tenant_id=%s AND task=%s AND lease_until>clock_timestamp()""",
                (g["deadline"], self._limits(c)["lease_seconds"], self.tid, lease.task),
            )
            return c.rowcount == 1

    def authority(self, lease):
        return self.policy.bind(lease.task, lease.grant, lease_key=lease.key)

    def reserve(self, lease, key):
        """Reserve one stable side-effect ID. False means do not execute."""
        with self.policy.tx() as c:
            if not self._current(c, lease):
                return False
            c.execute(
                """INSERT INTO execution_effects(tenant_id,task,effect_key,fence)
              VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (self.tid, lease.task, opaque(key), lease.fence),
            )
            if not c.rowcount:
                return False
            self._log(c, lease.task, "effect_reserved")
            return True

    def receipt(self, lease, key, ref):
        with self.policy.tx() as c:
            if not self._current(c, lease):
                return False
            c.execute(
                """UPDATE execution_effects SET receipt_ref=%s WHERE tenant_id=%s
              AND task=%s AND effect_key=%s AND fence=%s AND receipt_ref IS NULL""",
                (opaque(ref), self.tid, lease.task, opaque(key), lease.fence),
            )
            if not c.rowcount:
                return False
            self._log(c, lease.task, "effect_recorded")
            return True

    def finish(self, lease, result):
        with self.policy.tx() as c:
            if not self._current(c, lease):
                return False
            if self._uncertain(c, lease.task):
                self._end(c, lease.task, "failed", "reconcile_effect")
                return False
            if result is None:
                self._end(c, lease.task, "failed", "handler_failed")
                return False
            self._end(c, lease.task, "completed", "completed", opaque(result))
            return True

    async def run_once(self, roles, handler):
        lease = await asyncio.to_thread(self.claim, roles)
        if not lease:
            return False
        job = asyncio.create_task(handler(lease, self.authority(lease)))
        try:
            while True:
                done, _ = await asyncio.wait({job}, timeout=min(1.0, lease.seconds / 3))
                if done:
                    try:
                        result = job.result()
                    except Exception:
                        await asyncio.to_thread(self.finish, lease, None)
                        raise
                    return await asyncio.to_thread(self.finish, lease, result)
                if not await asyncio.to_thread(self.heartbeat, lease):
                    return False
        finally:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)

    async def serve(self, roles, handler, stop, slots=1):
        if not 1 <= slots <= 128:
            raise ValueError("invalid local slots")

        async def loop():
            while not stop.is_set():
                try:
                    if await self.run_once(roles, handler):
                        continue
                except Exception:  # noqa: BLE001 - isolate each job and redact provider errors
                    LOG.error(
                        "Worker iteration failed. Check scheduler health and task audit."
                    )
                await asyncio.sleep(0.3)

        async with asyncio.TaskGroup() as group:
            for _ in range(slots):
                group.create_task(loop())

    def adk_handler(self, builder, execute):
        """Build a fresh guarded App per attempt. Deployment supplies session and input resolution."""
        from .factory import create

        async def handle(lease, authority):
            app = await create(
                lease.role, zone=self.policy.zone, authority=authority, builder=builder
            )
            return await execute(app, lease, authority)

        return handle
