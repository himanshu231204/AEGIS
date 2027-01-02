"""MCP downstream boundary for transaction-local effects. No network calls in apply()."""

import asyncio
import hashlib
import json
from uuid import uuid4

from psycopg.types.json import Jsonb

from .contracts.gateway import Failure
from .contracts.tools import TOOLS
from .policy import one
from .supervisor import Lease, opaque


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def checkpoint(c, lease, key, data):
    """Use a pre-authorized checkpoint reference as the durable operation key."""
    c.execute(
        """INSERT INTO artifacts(tenant_id,task,artifact_key,kind,object_ref,digest)
        VALUES(current_setting('mutex_ai.tenant_id')::uuid,%s,%s,'checkpoint',%s,%s)""",
        (lease.task, key, key, digest(data)),
    )
    return {"checkpointRef": key}


class TransactionalPorts:
    """Bind one trusted logical operation ID across retries and worker replacement."""

    def __init__(self, supervisor, lease, key, read, *, writers=None):
        self.worker = supervisor
        self.lease = lease
        self.key = opaque(key)
        self.auth = supervisor.authority(lease)
        self.read = read
        self.writers = {"case.route": checkpoint, **(writers or {})}

    @classmethod
    def downstream(cls, worker, grant, key, read, *, writers=None):
        """Recover the exact attempt from a verified MCP credential on another host."""
        if grant.tenant != str(worker.tid) or grant.zone != worker.policy.zone:
            raise Failure(403)
        with worker.policy.tx() as c:
            row = one(
                c,
                """SELECT q.task,q.worker,q.fence,q.lease_key,g.id,a.code,l.lease_seconds
                FROM execution_queue q JOIN execution_grants g USING(tenant_id,task)
                JOIN scheduler_limits l USING(tenant_id)
                JOIN tasks t ON (t.tenant_id,t.id)=(q.tenant_id,q.task)
                JOIN agents a ON (a.tenant_id,a.id)=(t.tenant_id,t.receiver)
                WHERE q.tenant_id=%s AND q.worker=%s AND q.state='leased'
                AND q.lease_until>clock_timestamp() AND g.tool_token::text=%s
                AND t.job_key=%s AND a.code=%s""",
                worker.tid,
                worker.actor,
                grant.jti,
                grant.jobId,
                grant.sub,
            )
            if not row:
                raise Failure(403)
            lease = Lease(
                row["task"],
                row["code"],
                row["worker"],
                row["fence"],
                row["lease_seconds"],
                row["lease_key"],
                row["id"],
            )
            if not worker._current(c, lease):
                raise Failure(403)
        return cls(worker, lease, key, read, writers=writers)

    def allow(self, grant, operation, data):
        if (
            operation.startswith("tool:")
            and TOOLS[operation[5:]][3]
            and "validatedOutput" not in data
        ):
            return self.auth.decide(
                "prepare",
                {"operation": operation, "tool": operation[5:], "data": data},
                token=grant,
            )
        return self.auth.allow(grant, operation, data)

    async def execute(self, grant, operation, data):
        if operation.startswith("tool:") and TOOLS[operation[5:]][3]:
            return await asyncio.to_thread(self.commit, grant, operation, data)
        return await self.read(grant, operation, data)

    def commit(self, grant, operation, data):
        name = operation.removeprefix("tool:")
        if operation != "tool:" + name or name not in TOOLS or not TOOLS[name][3]:
            raise Failure(403)
        _, request, response, _ = TOOLS[name]
        data = request.model_validate(data).model_dump(mode="json")
        fingerprint = digest(data)
        worker, lease = self.worker, self.lease
        identity = (worker.tid, lease.task, self.key)
        with worker.policy.tx() as c:
            if not worker._current(c, lease):
                raise Failure(403)
            row = one(
                c,
                """SELECT e.receipt_ref,r.operation,r.request_digest,r.result
              FROM execution_effects e LEFT JOIN effect_results r USING(tenant_id,task,effect_key)
              WHERE e.tenant_id=%s AND e.task=%s AND e.effect_key=%s FOR UPDATE OF e""",
                *identity,
            )

            def verify(stage, payload):
                if not self.auth._decide(
                    c,
                    stage,
                    {"operation": operation, "tool": name, "data": payload},
                    token=grant,
                ):
                    raise Failure(403)

            verify("prepare" if row else "execute", data)
            if row:
                if not row["receipt_ref"] or (
                    row["operation"],
                    row["request_digest"],
                ) != (operation, fingerprint):
                    raise Failure(409)
                result = row["result"]
            else:
                if name not in self.writers:
                    raise Failure(503)
                c.execute(
                    """INSERT INTO execution_effects(tenant_id,task,effect_key,fence,receipt_ref)
                   VALUES(%s,%s,%s,%s,%s)""",
                    (*identity, lease.fence, uuid4().hex),
                )
                result = self.writers[name](c, lease, self.key, data)
            out = response.model_validate(result).model_dump(mode="json")
            verify("response", {"validatedOutput": out})
            if not row:
                c.execute(
                    """INSERT INTO effect_results(tenant_id,task,effect_key,operation,request_digest,result)
                  VALUES(%s,%s,%s,%s,%s,%s)""",
                    (*identity, operation, fingerprint, Jsonb(out)),
                )
            worker._log(c, lease.task, "effect_replayed" if row else "effect_committed")
            if not worker._current(c, lease):
                raise Failure(403)
            return out


def publish_prepared(name, task, expected, output):
    """Publish a trusted, staged provider result. Only the DB publication is transactional."""
    if name not in ("fixture.redact", "fixture.stage", "mock.run"):
        raise ValueError("invalid publisher")
    _, req, res, _ = TOOLS[name]
    fingerprint = digest(req.model_validate(expected).model_dump(mode="json"))
    result = res.model_validate(output).model_dump(mode="json")

    def publish(c, lease, key, data):
        if task != lease.task or digest(data) != fingerprint:
            raise Failure(409)
        if name == "fixture.redact":
            c.execute(
                """INSERT INTO artifacts(tenant_id,task,artifact_key,kind,object_ref,digest)
                VALUES(current_setting('mutex_ai.tenant_id')::uuid,%s,%s,'synthetic',%s,%s)""",
                (task, key, result["syntheticRef"], fingerprint),
            )
        elif name == "fixture.stage":
            c.execute(
                """INSERT INTO exports(tenant_id,rev,opaque_token,draft_ref)
                SELECT tenant_id,rev,gen_random_uuid(),%s FROM tasks t
                WHERE t.id=%s AND EXISTS (
                  SELECT 1 FROM artifacts a WHERE (a.tenant_id,a.task)=(t.tenant_id,t.id)
                    AND a.kind='synthetic' AND a.object_ref=%s)""",
                (result["draftRef"], task, data["syntheticRef"]),
            )
        else:
            if result["fixtureRef"] != data["fixtureRef"]:
                raise Failure(409)
            c.execute(
                """INSERT INTO traces(tenant_id,run,suite,fixture,trace_ref)
                SELECT r.tenant_id,r.id,r.suite,f.id,%s FROM tasks t
                JOIN revisions v ON (v.tenant_id,v.id)=(t.tenant_id,t.rev)
                JOIN runs r ON (r.tenant_id,r.scope)=(v.tenant_id,v.scope)
                JOIN fixtures f ON (f.tenant_id,f.suite)=(r.tenant_id,r.suite)
                WHERE t.id=%s AND f.fixture_ref=%s AND r.seed=%s""",
                (result["traceRef"], task, data["fixtureRef"], data["seed"]),
            )
        if c.rowcount != 1:
            raise Failure(409)
        return result

    return publish
