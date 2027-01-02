"""Internal policy service. Trusted admission binds identity, tenant and task."""

import asyncio
from contextlib import contextmanager
from uuid import UUID, uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from .contracts.models import AGENTS
from .contracts.tools import TOOLS
from .factory import PROFILES


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    # One run per attempt. Matches scheduler_limits.max_attempts.
    runs: int = Field(default=3, ge=0, le=100)
    models: int = Field(default=6, ge=0, le=100)
    attempts: int = Field(default=8, ge=0, le=100)
    tools: int = Field(default=8, ge=0, le=100)
    dispatches: int = Field(default=2, ge=0, le=100)


COST = {
    "run": "runs",
    "model.request": "models",
    "tool.request": "attempts",
    "dispatch": "dispatches",
    "execute": "tools",
}
STAGES = {
    "input",
    "run",
    "agent",
    "model.request",
    "model.result",
    "tool.request",
    "tool.result",
    "event",
    "agent.finished",
    "run.finished",
}
# Request settings written by the trusted builder. They name fields, not resources.
SCHEMAS = {"tools", "response_schema", "response_json_schema"}
ERRORS = {"tool.error", "model.error", "agent.error", "run.error"}
GATE = {"prepare", "dispatch", "execute", "response", "catalog"}


def refs(value, proposals=True):
    """Yield references. With proposals=False, omit calls a model merely proposed."""
    if isinstance(value, dict):
        for key, v in value.items():
            if key == "function_call" and not proposals:
                continue
            if v is not None and (
                key.endswith(("Ref", "Refs")) or key in ("cursor", "nextCursor")
            ):
                yield from (v if isinstance(v, list) else [v])
            else:
                # Nothing inside a tool result can claim to be a proposal.
                yield from refs(v, proposals or key == "function_response")
    elif isinstance(value, list):
        for item in value:
            yield from refs(item, proposals)


def one(c, sql, *params):
    c.execute(sql, params)
    return c.fetchone()


def permitted(c, actor, permission):
    return (
        one(
            c,
            """SELECT 1 FROM memberships m JOIN roles r
      ON (r.tenant_id,r.id)=(m.tenant_id,m.role)
      WHERE m.tenant_id=current_setting('mutex_ai.tenant_id')::uuid
      AND m.principal=%s AND %s=ANY(r.permissions)""",
            actor,
            permission,
        )
        is not None
    )


def task_row(c, tenant, task):
    return one(
        c,
        """SELECT t.id,t.parent,t.rev,t.job_key,t.status,t.deadline,t.initiator,
       a.code,a.kind,a.id agent_id,parent.code caller,w.reference,w.state work_state,r.version,
       s.adk_session,s.expires_at session_end,p.subject,
       NOT EXISTS (SELECT 1 FROM revisions newer WHERE newer.tenant_id=t.tenant_id
        AND newer.scope=r.scope AND newer.version>r.version) current_revision
       FROM tasks t JOIN agents a ON (a.tenant_id,a.id)=(t.tenant_id,t.receiver)
       LEFT JOIN agents parent ON (parent.tenant_id,parent.id)=(t.tenant_id,t.caller)
       JOIN revisions r ON (r.tenant_id,r.id)=(t.tenant_id,t.rev)
       JOIN work w ON (w.tenant_id,w.id)=(t.tenant_id,r.scope)
       JOIN principals p ON (p.tenant_id,p.id)=(t.tenant_id,t.initiator)
       JOIN sessions s ON (s.tenant_id,s.task)=(t.tenant_id,t.id)
       WHERE t.tenant_id=%s AND t.id=%s FOR UPDATE OF t,w,s""",
        tenant,
        task,
    )


def live(c, tenant, t, zone):
    if (
        not t
        or t["work_state"]
        not in {"open", "active", "investigating", "review", "verifying"}
        or t["status"] not in ("submitted", "working")
    ):
        return False
    # A started root keeps its pinned revision and carries its children with it.
    # Superseded work that has not started is refused.
    if not t["current_revision"] and not t["parent"] and t["status"] != "working":
        return False
    code = t["code"]
    if AGENTS.get(code, {}).get("zone") != zone or t["kind"] != AGENTS[code]["kind"]:
        return False
    if t["caller"] and code not in AGENTS[t["caller"]]["delegates"]:
        return False
    if not t["caller"] and code not in ("C0", "R0"):
        return False
    if not permitted(c, t["initiator"], "invoke:" + code):
        return False
    if t["parent"]:
        # A stopped or expired parent invalidates every descendant, even after resume.
        parent = task_row(c, tenant, t["parent"])
        if not parent or not live(c, tenant, parent, zone):
            return False
        if not one(
            c,
            """SELECT 1 FROM execution_grants g CROSS JOIN deployment_switch d
                WHERE g.tenant_id=%s AND g.task=%s AND g.revoked_at IS NULL AND g.epoch=d.epoch
                AND least(g.expires_at,%s::timestamptz,%s::timestamptz)>clock_timestamp()""",
            tenant,
            t["parent"],
            parent["deadline"],
            parent["session_end"],
        ):
            return False
    return not one(
        c,
        "SELECT 1 FROM policy_stops WHERE tenant_id=%s AND target=ANY(%s)",
        tenant,
        ["tenant", "role:" + code, "task:" + str(t["id"])],
    )


def record(c, tenant, actor, task, action, reason):
    c.execute(
        """INSERT INTO audit(tenant_id,actor,task,action,details_ref,trace_id)
      VALUES(%s,%s,%s,%s,%s,%s)""",
        (tenant, actor, task, action, reason, str(uuid4())),
    )


class Policy:
    def __init__(self, pool, zone, tenant):
        if zone not in {"lab", "operations"}:
            raise ValueError("zone")
        self.pool, self.zone, self.tenant = pool, zone, UUID(str(tenant))

    def _scope(self, c):
        c.execute("SET LOCAL search_path = mutex_ai,pg_catalog")
        c.execute("SET LOCAL lock_timeout='600ms'")
        c.execute("SET LOCAL statement_timeout='1s'")
        one(c, "SELECT set_config('mutex_ai.tenant_id',%s,true)", str(self.tenant))

    @contextmanager
    def tx(self):
        with (
            self.pool.connection(timeout=1) as db,
            db.transaction(),
            db.cursor(row_factory=dict_row) as c,
        ):
            self._scope(c)
            # Short tenant-local critical section. Never hold across provider calls.
            one(
                c,
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                str(self.tenant),
            )
            yield c

    @contextmanager
    def read(self):
        """Read one snapshot without the tenant lock. Never use it to authorize a write."""
        with (
            self.pool.connection(timeout=1) as db,
            db.transaction(),
            db.cursor(row_factory=dict_row) as c,
        ):
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            self._scope(c)
            yield c

    def issue(
        self, actor, task, tools, resources, limits: Limits, shared: Limits, ttl=60
    ):
        actor, task = UUID(str(actor)), UUID(str(task))
        if not isinstance(limits, Limits) or not isinstance(shared, Limits):
            raise TypeError("limits")
        tools, resources = sorted(set(tools)), sorted(set(resources))
        if type(ttl) is not int or not 1 <= ttl <= 300:
            raise ValueError("ttl")
        with self.tx() as c:
            return self._issue(
                c, actor, task, tools, resources, limits, shared, ttl=ttl
            )

    def _issue(self, c, actor, task, tools, resources, limits, shared, *, ttl):
        """Issue inside the caller's transaction. Arguments are already validated."""
        switch = one(c, "SELECT * FROM deployment_switch FOR SHARE")
        t = task_row(c, self.tenant, task)
        if (
            not permitted(c, actor, "policy.issue")
            or switch["paused"]
            or not live(c, self.tenant, t, self.zone)
            or (not t["parent"] and not t["current_revision"])
        ):
            record(c, self.tenant, actor, None, "grant", "denied")
            return None
        c.execute(
            "SELECT tool FROM tool_grants WHERE tenant_id=%s AND agent=%s",
            (self.tenant, t["agent_id"]),
        )
        allowed = set(AGENTS[t["code"]]["tools"]) & {v["tool"] for v in c.fetchall()}
        if t["parent"]:
            parent_grant = one(
                c,
                "SELECT resources FROM execution_grants WHERE tenant_id=%s AND task=%s",
                self.tenant,
                t["parent"],
            )
            if not parent_grant or not set(resources) <= set(parent_grant["resources"]):
                record(c, self.tenant, actor, task, "grant", "scope_expansion")
                return None
        if not set(tools) <= allowed or one(
            c,
            "SELECT 1 FROM execution_grants WHERE tenant_id=%s AND task=%s",
            self.tenant,
            task,
        ):
            record(c, self.tenant, actor, task, "grant", "invalid_scope_or_duplicate")
            return None
        expiry = one(
            c,
            "SELECT least(%s::timestamptz,%s::timestamptz,clock_timestamp()+%s*interval '1 second') AS until",
            t["deadline"],
            t["session_end"],
            ttl,
        )["until"]
        if expiry <= one(c, "SELECT clock_timestamp() AS ts")["ts"]:
            record(c, self.tenant, actor, task, "grant", "expired")
            return None
        c.execute(
            "INSERT INTO execution_budgets VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
            (self.tenant, t["rev"], Jsonb(shared.model_dump())),
        )
        grant = one(
            c,
            """INSERT INTO execution_grants(tenant_id,task,issuer,expires_at,tools,resources,remaining,epoch)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id,agent_token,tool_token,expires_at""",
            self.tenant,
            task,
            actor,
            expiry,
            tools,
            resources,
            Jsonb(limits.model_dump()),
            switch["epoch"],
        )
        record(c, self.tenant, actor, task, "grant", "issued")
        return grant

    def stop(self, actor, *, role=None, task=None, resume=False):
        if task is not None:
            task = UUID(str(task))
        if role is not None and (task is not None or AGENTS[role]["zone"] != self.zone):
            raise ValueError("target")
        target = (
            "role:" + role
            if role
            else "task:" + str(UUID(str(task)))
            if task
            else "tenant"
        )
        action = "resume" if resume else "stop"
        with self.tx() as c:
            if not permitted(c, actor, "policy." + action):
                record(c, self.tenant, actor, None, action, "denied")
                return False
            if resume:
                c.execute(
                    "DELETE FROM policy_stops WHERE tenant_id=%s AND target=%s",
                    (self.tenant, target),
                )
            else:
                c.execute(
                    "INSERT INTO policy_stops VALUES(%s,%s) ON CONFLICT DO NOTHING",
                    (self.tenant, target),
                )
                c.execute(
                    """UPDATE execution_grants g SET revoked_at=clock_timestamp()
                    FROM tasks t JOIN agents a ON (a.tenant_id,a.id)=(t.tenant_id,t.receiver)
                    WHERE g.tenant_id=%s AND (g.tenant_id,g.task)=(t.tenant_id,t.id)
                    AND g.revoked_at IS NULL AND %s IN ('tenant','role:'||a.code,'task:'||t.id::text)""",
                    (self.tenant, target),
                )
            record(c, self.tenant, actor, None, action, target)
            return True

    def bind(self, task, grant_id, *, lease_key=None):
        return BoundAuthority(self, UUID(str(task)), UUID(str(grant_id)), lease_key)


class BoundAuthority:
    """One immutable assignment per factory instance. No tenant from a model."""

    def __init__(self, policy, task, grant_id, lease_key=None):
        self.lease_key = lease_key
        self.policy, self.task, self.grant_id = policy, task, grant_id

    def _evaluate(self, c, t, g, stage, data, who, token):
        if not g or not live(c, self.policy.tenant, t, self.policy.zone):
            return "inactive"
        code = t["code"]
        if who is not None:
            if stage not in STAGES or (
                who.role,
                who.zone,
                who.app,
                who.user,
                who.session,
            ) != (
                code,
                self.policy.zone,
                code.lower() + "_" + AGENTS[code]["name"].lower().replace(" ", "_"),
                t["subject"],
                t["adk_session"],
            ):
                return "binding"
        elif token is not None:
            if stage not in GATE:
                return "stage"
            sender = t["caller"] or {"C0": "case-service", "R0": "lab-broker"}.get(code)
            agent = data["operation"].startswith("invoke:")
            expected = sender if agent else code
            if (
                token.zone,
                token.tenant,
                token.scopeRef,
                token.jobId,
                token.revision,
                token.sub,
                token.jti,
            ) != (
                self.policy.zone,
                str(self.policy.tenant),
                t["reference"],
                t["job_key"],
                t["version"],
                expected,
                str(g["agent_token" if agent else "tool_token"]),
            ):
                return "binding"
            if agent and data["operation"] != "invoke:" + code:
                return "receiver"
            if data["operation"] not in token.scope.split():
                return "scope"
            if stage == "catalog" and any(
                s[5:] not in g["tools"]
                for s in token.scope.split()
                if s.startswith("tool:")
            ):
                return "scope"
        elif stage != "ready" or data != [self.policy.zone, code]:
            return "binding"
        if stage.startswith("model."):
            if t["kind"] != "llm":
                return "model"
            if stage == "model.request" and not any(
                code in p["agents"] and data.get("model") == "openai/" + p["alias"]
                for p in PROFILES
            ):
                return "model"
        if stage in ("tool.request", "tool.result", "execute", "prepare") or (
            stage == "response" and data["operation"].startswith("tool:")
        ):
            name = data.get("tool")
            if name not in AGENTS[code]["tools"] or name not in g["tools"]:
                return "tool"
            if not one(
                c,
                "SELECT 1 FROM tool_grants WHERE tenant_id=%s AND agent=%s AND tool=%s",
                self.policy.tenant,
                t["agent_id"],
                name,
            ):
                return "tool"
            # Superseded work may checkpoint and report. It cannot publish.
            if (
                stage in ("prepare", "execute")
                and not t["current_revision"]
                and TOOLS[name][3]
                and name != "case.route"
            ):
                return "superseded"
        resources = set(g["resources"])
        # A proposed call grants nothing. Its references are checked at tool.request
        # and again at the gateway. Results and all other content are checked here.
        proposals = stage not in ("model.request", "model.result", "event")
        content = data
        if stage == "model.request":
            config = data.get("config") or {}
            content = {
                **data,
                "config": {k: v for k, v in config.items() if k not in SCHEMAS},
            }
        if not set(refs(content, proposals)) <= resources:
            return "resource"
        if not one(
            c,
            "SELECT 1 WHERE clock_timestamp()<least(%s::timestamptz,%s::timestamptz,%s::timestamptz)",
            g["expires_at"],
            t["deadline"],
            t["session_end"],
        ):
            return "expired"
        key = COST.get(stage)
        if key:
            b = one(
                c,
                "SELECT remaining FROM execution_budgets WHERE tenant_id=%s AND rev=%s FOR UPDATE",
                self.policy.tenant,
                t["rev"],
            )
            if not b or min(g["remaining"].get(key, 0), b["remaining"].get(key, 0)) < 1:
                return "budget"
            for row in (g, b):
                row["remaining"][key] -= 1
            c.execute(
                "UPDATE execution_grants SET remaining=%s WHERE tenant_id=%s AND id=%s",
                (Jsonb(g["remaining"]), self.policy.tenant, self.grant_id),
            )
            c.execute(
                "UPDATE execution_budgets SET remaining=%s WHERE tenant_id=%s AND rev=%s",
                (Jsonb(b["remaining"]), self.policy.tenant, t["rev"]),
            )
        return "allow"

    def decide(self, stage, data, who=None, token=None):
        with self.policy.tx() as c:
            return self._decide(c, stage, data, who, token)

    def _decide(self, c, stage, data, who=None, token=None):
        tid = self.policy.tenant
        switch = one(c, "SELECT * FROM deployment_switch FOR SHARE")
        t = task_row(c, tid, self.task)
        if not t:
            return False
        g = one(
            c,
            """SELECT * FROM execution_grants WHERE tenant_id=%s AND task=%s AND id=%s
          AND revoked_at IS NULL AND epoch=%s FOR UPDATE""",
            tid,
            self.task,
            self.grant_id,
            switch["epoch"],
        )
        supervised = one(c, "SELECT 1 FROM scheduler_limits WHERE tenant_id=%s", tid)
        if (supervised or self.lease_key is not None) and not one(
            c,
            """SELECT 1 FROM execution_queue q
            JOIN memberships m ON (m.tenant_id,m.principal)=(q.tenant_id,q.worker)
            JOIN roles r ON (r.tenant_id,r.id)=(m.tenant_id,m.role)
            WHERE q.tenant_id=%s AND q.task=%s AND q.state='leased'
            AND q.lease_key=%s AND q.lease_until>clock_timestamp()
            AND %s=ANY(r.permissions)""",
            tid,
            self.task,
            self.lease_key,
            "worker:" + t["code"],
        ):
            record(c, tid, t["initiator"], self.task, "policy.lease", "fenced")
            return False
        reason = (
            "paused"
            if switch["paused"]
            else self._evaluate(c, t, g, stage, data, who, token)
        )
        op = stage if stage in STAGES | GATE | {"ready"} else "unknown"
        if (
            stage in {"tool.request", "tool.result", "execute"}
            and data.get("tool") in AGENTS[t["code"]]["tools"]
        ):
            op += ":" + data["tool"]
        record(c, tid, t["initiator"], self.task, "policy." + op, reason)
        return reason == "allow"

    async def ready(self, zone, role):
        return await asyncio.to_thread(self.decide, "ready", [zone, role])

    async def authorize(self, subject, stage, payload):
        return await asyncio.to_thread(self.decide, stage, payload, subject)

    async def audit(self, subject, stage, outcome):
        def write():
            with self.policy.tx() as c:
                t = task_row(c, self.policy.tenant, self.task)
                if (
                    not t
                    or stage not in STAGES | ERRORS
                    or outcome not in {"allow", "deny", "error"}
                ):
                    return False
                record(
                    c,
                    self.policy.tenant,
                    t["initiator"],
                    self.task,
                    "hook." + stage,
                    outcome,
                )
                return True

        return await asyncio.to_thread(write)

    def allow(self, grant, operation, data):
        if operation == "tools:list":
            stage = "catalog"
        elif operation.startswith(("invoke:", "tool:")):
            stage = (
                "response"
                if "validatedOutput" in data
                else ("dispatch" if operation.startswith("invoke:") else "execute")
            )
        else:
            return False
        return self.decide(
            stage,
            {
                "operation": operation,
                "tool": operation.removeprefix("tool:"),
                "data": data,
            },
            token=grant,
        )


class PolicyPorts:
    """Bind to a trusted task dispatcher implementing the gateway execute port."""

    def __init__(self, authority, execute):
        self.authority = authority
        self.execute = execute

    def allow(self, grant, operation, data):
        if operation.startswith("tool:") and TOOLS[operation[5:]][3]:
            # Write tools require TransactionalPorts, even on direct runners.
            return False
        return self.authority.allow(grant, operation, data)
