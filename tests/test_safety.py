import logging
import unittest
from types import SimpleNamespace

from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import Workflow
from google.genai import types

from aegis_runtime.factory import create, guarded_runner
from aegis_runtime.safety import DENIED, Blocked
from contracts.models import AGENTS


class FakeAuthority:
    def __init__(self):
        self.log = []
        self.deny = None
        self.live = True

    async def ready(self, zone, role):
        return self.live

    async def authorize(self, who, stage, data):
        return self.live and stage != self.deny

    async def audit(self, who, stage, outcome):
        self.log.append((stage, outcome))
        return True


class LocalModel(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        replied = any(
            p.function_response for c in llm_request.contents for p in c.parts or []
        )
        part = (
            types.Part(text="done")
            if replied
            else types.Part.from_function_call(
                name="asset_read", args={"assetRef": "a", "limit": 1, "cursor": None}
            )
        )
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


class ScriptedModel(BaseLlm):
    """Replay fixed tool calls, then answer."""

    calls: list

    async def generate_content_async(self, llm_request, stream=False):
        done = sum(
            bool(p.function_response)
            for c in llm_request.contents
            for p in c.parts or []
        )
        part = types.Part(text="done")
        if done < len(self.calls):
            name, args = self.calls[done]
            part = types.Part.from_function_call(name=name, args=args)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


GOOD = ("asset_read", {"assetRef": "a", "limit": 1, "cursor": None})
TOO_MANY = ("asset_read", {"assetRef": "a", "limit": 500, "cursor": None})
UNKNOWN = ("account_disable", {"user": "alice"})


class SafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.auth = FakeAuthority()
        self.calls = []
        self.app = await create(
            "B1", zone="operations", authority=self.auth, builder=self.builder
        )
        self.ctx = SimpleNamespace(
            session=SimpleNamespace(id="s", app_name=self.app.name, user_id="u"),
            invocation_id="i",
        )

    def builder(self, role, text, route):
        async def asset_read(
            assetRef: str, limit: int, cursor: str | None = None
        ) -> dict:
            """Read sample metadata."""
            self.calls.append(assetRef)
            return {
                "evidenceRefs": ["e"],
                "observations": [],
                "freshness": "fresh",
                "asOf": None,
                "nextCursor": None,
            }

        def noop(node_input: str):
            return node_input

        if not route:
            return Workflow(name=role, edges=[("START", noop)])
        return LlmAgent(
            name=role,
            model=LocalModel(model=route),
            instruction=text,
            tools=[asset_read] if role == "B1" else [],
        )

    async def invoke(self):
        sessions = InMemorySessionService()
        session = await sessions.create_session(
            app_name=self.app.name, user_id="tester"
        )
        runner = guarded_runner(self.app, sessions)
        try:
            async for _ in runner.run_async(
                user_id="tester",
                session_id=session.id,
                new_message=types.Content(
                    role="user", parts=[types.Part(text="hello")]
                ),
            ):
                pass
        finally:
            await runner.close()

    async def test_allowed(self):
        await self.invoke()
        self.assertEqual(self.calls, ["a"])
        for stage in (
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
        ):
            self.assertIn((stage, "allow"), self.auth.log)

    async def test_revoked(self):
        original = self.auth.authorize

        async def revoke(who, stage, data):
            if stage == "tool.request":
                self.auth.live = False
            return await original(who, stage, data)

        self.auth.authorize = revoke
        logging.disable(logging.CRITICAL)
        try:
            with self.assertRaises(RuntimeError):
                await self.invoke()
        finally:
            logging.disable(logging.NOTSET)
        self.assertEqual(self.calls, [])
        self.assertIn(("tool.request", "deny"), self.auth.log)

    def script(self, *calls):
        route = self.app.root_agent.model.model
        self.app.root_agent.model = ScriptedModel(model=route, calls=list(calls))

    async def test_denied_calls_do_not_end_the_investigation(self):
        self.script(TOO_MANY, UNKNOWN, GOOD)
        await self.invoke()
        self.assertEqual(self.calls, ["a"])
        self.assertEqual(self.auth.log.count(("tool.request", "deny")), 2)
        self.assertIn(("run.finished", "allow"), self.auth.log)

    async def test_out_of_scope_call_is_refused_without_running(self):
        self.auth.deny = "tool.request"
        self.script(GOOD)
        await self.invoke()
        self.assertEqual(self.calls, [])
        self.assertIn(("tool.request", "deny"), self.auth.log)

    async def test_repeated_denials_end_the_run(self):
        self.script(UNKNOWN, TOO_MANY, UNKNOWN, GOOD)
        logging.disable(logging.CRITICAL)
        try:
            with self.assertRaises(RuntimeError):
                await self.invoke()
        finally:
            logging.disable(logging.NOTSET)
        self.assertEqual(self.calls, [])

    async def test_failed_policy_check_ends_the_run(self):
        authorize = self.auth.authorize

        async def outage(who, stage, data):
            if stage == "tool.request":
                raise TimeoutError
            return await authorize(who, stage, data)

        self.auth.authorize = outage
        self.script(GOOD)
        logging.disable(logging.CRITICAL)
        try:
            with self.assertRaises(RuntimeError):
                await self.invoke()
        finally:
            logging.disable(logging.NOTSET)
        self.assertEqual(self.calls, [])

    async def test_tool_cannot_imitate_a_denial(self):
        plugin = self.app.plugins[2]
        args = {"assetRef": "a", "limit": 1, "cursor": None}
        call = {
            "tool": SimpleNamespace(name="asset_read"),
            "tool_context": self.ctx,
            "tool_args": args,
        }
        self.assertIsNone(await plugin.before_tool_callback(**call))
        with self.assertRaises(Blocked):
            await plugin.after_tool_callback(**call, result=dict(DENIED))
        self.assertIn(("tool.result", "deny"), self.auth.log)

    async def test_all_roles(self):
        for role, a in AGENTS.items():
            app = await create(
                role, zone=a["zone"], builder=self.builder, authority=self.auth
            )
            self.assertEqual(len(app.plugins), 6)

    async def test_startup(self):
        self.app.plugins.pop()
        with self.assertRaises(ValueError):
            guarded_runner(self.app, InMemorySessionService())
        self.auth.live = False
        with self.assertRaises(RuntimeError):
            await create(
                "B1", zone="operations", builder=self.builder, authority=self.auth
            )
        with self.assertRaises(ValueError):
            await create("B1", zone="lab", builder=self.builder, authority=self.auth)

    async def test_tool_contract(self):
        plugin = self.app.plugins[2]
        for name, args in [("mock_run", {}), ("asset_read", {"tenant": "x"})]:
            self.assertEqual(
                await plugin.before_tool_callback(
                    tool=SimpleNamespace(name=name),
                    tool_context=self.ctx,
                    tool_args=args,
                ),
                DENIED,
            )
        # Credentials in arguments are never treated as a correctable mistake.
        self.ctx.invocation_id = "secret"
        with self.assertRaises(Blocked):
            await plugin.before_tool_callback(
                tool=SimpleNamespace(name="asset_read"),
                tool_context=self.ctx,
                tool_args={"assetRef": "password=canary"},
            )
        workflow = await create(
            "C0", zone="operations", authority=self.auth, builder=self.builder
        )
        self.ctx.session.app_name = workflow.name
        with self.assertRaises(Blocked):
            await workflow.plugins[2].before_tool_callback(
                tool=SimpleNamespace(name="mock_run"),
                tool_context=self.ctx,
                tool_args={},
            )
        self.ctx.session.app_name = self.app.name
        with self.assertRaises(Blocked):
            await plugin.after_tool_callback(
                tool=SimpleNamespace(name="asset_read"),
                tool_context=self.ctx,
                tool_args={"assetRef": "a", "limit": 1, "cursor": None},
                result={"secret": "x"},
            )

    async def test_signin_diagnostic_and_credentials(self):
        ctl = self.app.plugins[0].controls
        message = "Invalid password: user alice"
        await ctl.check(self.ctx, "input", {"reason": message})
        await ctl.check(
            self.ctx, "input", {"text": '{"reason":"Invalid password: user alice"}'}
        )
        await ctl.check(self.ctx, "event", {"parts": [{"text": message}]})
        for payload in (
            {"password": "canary"},
            {"text": '{"reason":"password=canary","reason":"ok"}'},
            {"text": '{"reason":"Invalid password: user alice","password":"canary"}'},
            {"reason": message, "nested": [{"apiKey": "canary"}]},
            {"reason": message + " password=canary"},
            {"text": "password: canary"},
            {"text": "Invalid password: user alice Bearer canary"},
            {"authorization": "Basic canary"},
            {"nested": {"access_token": "canary"}},
            {"text": "-----BEGIN PRIVATE KEY-----"},
        ):
            with self.subTest(payload=payload), self.assertRaises(Blocked):
                await ctl.check(self.ctx, "input", payload)
        self.assertNotIn("canary", str(self.auth.log))

    async def test_secret_and_audit(self):
        ctl = self.app.plugins[0].controls
        with self.assertRaises(Blocked):
            await ctl.check(self.ctx, "input", {"text": "Bearer SAMPLE"})
        self.assertNotIn("SAMPLE", str(self.auth.log))

        async def broken(*args):
            raise OSError("sensitive")

        self.auth.audit = broken
        with self.assertRaisesRegex(Blocked, "audit_unavailable"):
            await ctl.check(self.ctx, "input")

    async def test_state(self):
        from google.adk.events import Event, EventActions

        event = Event(
            author="B1", actions=EventActions(state_delta={"app:foreign": "x"})
        )
        with self.assertRaises(Blocked):
            await self.app.plugins[3].on_event_callback(
                invocation_context=self.ctx, event=event
            )

    async def test_wrong_session_and_route(self):
        ctl = self.app.plugins[0].controls
        self.ctx.session.app_name = "different"
        with self.assertRaises(Blocked):
            await ctl.check(self.ctx, "run")
        self.ctx.session.app_name = self.app.name
        from google.adk.models.llm_request import LlmRequest

        with self.assertRaises(Blocked):
            await self.app.plugins[1].before_model_callback(
                callback_context=self.ctx, llm_request=LlmRequest(model="other")
            )

    async def test_swapped_root(self):
        self.app.root_agent = self.builder("B1", "changed", "openai/ops.analysis")
        with self.assertRaises(ValueError):
            guarded_runner(self.app, InMemorySessionService())

    async def test_policy_unavailable(self):
        async def broken(*args):
            raise OSError("secret")

        self.auth.authorize = broken
        with self.assertRaises(Blocked):
            await self.app.plugins[0].controls.check(self.ctx, "run")
        self.assertEqual(self.auth.log, [("run", "deny")])
