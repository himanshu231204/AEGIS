"""App-level controls for ADK 2.17.1. No implicit allow or model retries."""

import asyncio
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Protocol

from google.adk.plugins.base_plugin import BasePlugin
from pydantic import ValidationError

from .contracts.tools import TOOLS


@dataclass(frozen=True, repr=False)
class Subject:
    zone: str
    role: str
    app: str
    user: str
    session: str
    invocation: str


class Authority(Protocol):
    """Local trusted adapters. Never forward callback payloads to telemetry."""

    async def ready(self, zone: str, role: str) -> bool: ...
    async def authorize(self, subject: Subject, stage: str, payload: dict) -> bool:
        """Resolve live task/grant, check data and reserve shared budgets."""
        ...

    async def audit(self, subject: Subject, stage: str, outcome: str) -> bool:
        """Return True only after recording the decision."""
        ...


class Blocked(RuntimeError):
    """Only fixed reason codes may leave a guard."""


# The only content a model sees for a denied call. The tool never runs.
DENIED = {"error": "tool_denied"}
MAX_DENIALS = 3

# Only exempt a complete diagnostic. Never strip assignments or bearer tokens
# from the middle of a string before deciding whether to block it.
SIGNIN_DIAGNOSTIC = re.compile(
    r"invalid password: user [A-Za-z0-9_.@-]{1,128}", re.IGNORECASE
)
CREDENTIAL_KEY = re.compile(
    r"(?:password|api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|authorization)",
    re.IGNORECASE,
)
SECRET = re.compile(
    r"(?i)\bbearer\s+[a-z0-9._~+/=-]+|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\b(?:password|api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret)\b[\x22']?\s*[:=]"
)


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("ambiguous fields")
    return result


def contains_secret(value, *, embedded=True):
    if isinstance(value, dict):
        return any(
            CREDENTIAL_KEY.fullmatch(str(k).strip())
            or contains_secret(str(k), embedded=False)
            or contains_secret(v, embedded=embedded)
            for k, v in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(contains_secret(v, embedded=embedded) for v in value)
    if isinstance(value, str):
        if embedded and value.lstrip().startswith(("{", "[")):
            try:
                parsed = json.loads(value, object_pairs_hook=_unique_fields)
            except json.JSONDecodeError:
                pass
            else:
                return contains_secret(parsed, embedded=False)
        return not SIGNIN_DIAGNOSTIC.fullmatch(value) and bool(SECRET.search(value))
    return False


async def answer(fn, *args):
    """Return True or False as given. None means the check itself failed."""
    try:
        async with asyncio.timeout(2):
            result = await fn(*args)
    except Exception:  # noqa: BLE001 - fail closed without logging sensitive errors
        return None
    return result if isinstance(result, bool) else None


async def confirmed(fn, *args):
    return await answer(fn, *args) is True


@dataclass(frozen=True, repr=False)
class Controls:
    role: str
    zone: str
    app: str
    authority: Authority
    route: str | None
    root: object
    tools: frozenset[str]
    session_keys: frozenset[str]
    # Opaque invocation IDs only. Apps are built per attempt.
    denials: Counter = field(default_factory=Counter)
    denied_calls: set = field(default_factory=set)

    async def check(
        self,
        ctx,
        stage,
        data=None,
        *,
        valid=True,
        terminal=False,
        recoverable=False,
    ):
        """Return True when allowed. False only for a recoverable denial."""
        s = ctx.session
        who = Subject(
            self.zone, self.role, self.app, s.user_id, s.id, ctx.invocation_id
        )
        safe = s.app_name == self.app and all((who.user, who.session, who.invocation))
        try:
            payload = data if data is not None else {}
            encoded = json.dumps(payload, allow_nan=False, ensure_ascii=False)
            safe = (
                safe and len(encoded.encode()) <= 65536 and not contains_secret(payload)
            )
        except (ValueError, TypeError, RecursionError):
            safe = False
        decision: bool | None = False
        if safe and valid:
            decision = await answer(self.authority.authorize, who, stage, payload)
        allowed = decision is True
        outcome = "error" if terminal else "allow" if allowed else "deny"
        if not await confirmed(self.authority.audit, who, stage, outcome):
            raise Blocked("audit_unavailable")
        if allowed and not terminal:
            return True
        # A live grant means the request was out of bounds, not that authority was
        # lost. Revocation, fencing, pauses and policy outages still end the run.
        if (
            recoverable
            and safe
            and decision is False
            and not terminal
            and await confirmed(self.authority.ready, self.zone, self.role)
        ):
            key = (s.id, ctx.invocation_id)
            self.denials[key] += 1
            if self.denials[key] < MAX_DENIALS:
                return False
        raise Blocked("operation_blocked")


class Guard(BasePlugin):
    def __init__(self, controls):
        super().__init__(name=type(self).__name__)
        self.controls = controls


class ScopePlugin(Guard):
    async def on_user_message_callback(self, *, invocation_context, user_message):
        await self.controls.check(
            invocation_context,
            "input",
            user_message.model_dump(mode="json", exclude_none=True),
        )

    async def before_run_callback(self, *, invocation_context):
        await self.controls.check(invocation_context, "run")

    async def before_agent_callback(self, *, agent, callback_context):
        await self.controls.check(callback_context, "agent", {"name": agent.name})


class ModelGuardPlugin(Guard):
    async def before_model_callback(self, *, callback_context, llm_request):
        route = self.controls.route
        await self.controls.check(
            callback_context,
            "model.request",
            {
                "model": llm_request.model,
                "contents": [
                    v.model_dump(mode="json", exclude_none=True)
                    for v in llm_request.contents
                ],
                "config": llm_request.config.model_dump(mode="json", exclude_none=True)
                if llm_request.config
                else {},
            },
            valid=bool(route) and llm_request.model == route,
        )

    async def after_model_callback(self, *, callback_context, llm_response):
        await self.controls.check(
            callback_context,
            "model.result",
            llm_response.model_dump(mode="json", exclude_none=True),
        )


class ToolGuardPlugin(Guard):
    @staticmethod
    def call(ctx):
        return ctx.session.id, ctx.invocation_id, getattr(ctx, "function_call_id", None)

    async def validate(self, ctx, tool, args, *, output=False, result=None):
        stage = "tool.result" if output else "tool.request"
        name = next(
            (n for n in self.controls.tools if tool.name in (n, n.replace(".", "_"))),
            None,
        )
        # Only a model can correct its request. A workflow node cannot.
        recoverable = bool(self.controls.route) and not output
        if name is None or name not in TOOLS:
            return await self.controls.check(
                ctx, stage, {"args": args}, valid=False, recoverable=recoverable
            )
        payload = {
            "tool": name,
            "args": args,
            "call_id": getattr(ctx, "function_call_id", None),
        }
        valid = True
        try:
            TOOLS[name][1].model_validate(args)
            if output:
                TOOLS[name][2].model_validate(result)
                payload["result"] = result
        except ValidationError:
            valid = False
        return await self.controls.check(
            ctx, stage, payload, valid=valid, recoverable=recoverable
        )

    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        if not await self.validate(tool_context, tool, tool_args):
            self.controls.denied_calls.add(self.call(tool_context))
            return dict(DENIED)

    async def after_tool_callback(self, *, tool, tool_args, tool_context, result):
        # Skip only a call this guard refused. A tool that ran is always checked,
        # even if it returns the same content.
        key = self.call(tool_context)
        if key in self.controls.denied_calls:
            self.controls.denied_calls.discard(key)
            if result == DENIED:
                return
        await self.validate(tool_context, tool, tool_args, output=True, result=result)


class EventGuardPlugin(Guard):
    async def on_event_callback(self, *, invocation_context, event):
        keys = set(event.actions.state_delta or {})
        valid = keys.issubset(self.controls.session_keys)
        await self.controls.check(
            invocation_context,
            "event",
            event.model_dump(mode="json", exclude_none=True),
            valid=valid,
        )


class RecoveryPlugin(Guard):
    async def on_tool_error_callback(self, *, tool, tool_args, tool_context, error):
        await self.controls.check(
            tool_context, "tool.error", valid=False, terminal=True
        )

    async def on_model_error_callback(self, *, callback_context, llm_request, error):
        await self.controls.check(
            callback_context, "model.error", valid=False, terminal=True
        )

    async def on_agent_error_callback(self, *, agent, callback_context, error):
        await self.controls.check(
            callback_context, "agent.error", valid=False, terminal=True
        )

    async def on_run_error_callback(self, *, invocation_context, error):
        await self.controls.check(
            invocation_context, "run.error", valid=False, terminal=True
        )


class MetricsPlugin(Guard):
    async def after_agent_callback(self, *, agent, callback_context):
        await self.controls.check(
            callback_context, "agent.finished", {"name": agent.name}
        )

    async def after_run_callback(self, *, invocation_context):
        await self.controls.check(invocation_context, "run.finished")


REQUIRED = (
    ScopePlugin,
    ModelGuardPlugin,
    ToolGuardPlugin,
    EventGuardPlugin,
    RecoveryPlugin,
    MetricsPlugin,
)
