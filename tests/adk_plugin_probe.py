"""Offline ADK 2.17.1 contract probe. No external tools, accounts or model calls."""

import asyncio
import unittest

from google.adk.agents import LlmAgent
from google.adk.agents.run_config import RunConfig, ToolThreadPoolConfig
from google.adk.apps.app import App
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


class LocalModel(BaseLlm):
    model: str = "offline"

    async def generate_content_async(self, llm_request, stream=False):
        replied = any(
            part.function_response is not None
            for content in llm_request.contents
            for part in content.parts or []
        )
        part = (
            types.Part(text="finished")
            if replied
            else types.Part.from_function_call(name="read_fixture", args={})
        )
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


class ProbePlugin(BasePlugin):
    def __init__(self, name, events, deny):
        super().__init__(name=name)
        self.events = events
        self.deny = deny

    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        self.events.append(self.name)
        if self.deny:
            return {"error": "denied"}
        return None


async def run_probe(deny):
    events = []

    async def read_fixture() -> dict:
        """Read a synthetic fixture."""
        events.append("executed")
        return {"result": "ok"}

    agent = LlmAgent(name="analyst", model=LocalModel(), tools=[read_fixture])
    app = App(
        name="offline_probe",
        root_agent=agent,
        plugins=[
            ProbePlugin("guard", events, deny),
            ProbePlugin("observer", events, False),
        ],
    )
    sessions = InMemorySessionService()
    session = await sessions.create_session(app_name=app.name, user_id="tester")
    runner = Runner(app=app, session_service=sessions)
    try:
        async for _ in runner.run_async(
            user_id="tester",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text="test")]),
            run_config=RunConfig(
                max_llm_calls=3,
                tool_thread_pool_config=ToolThreadPoolConfig(max_workers=2),
            ),
        ):
            pass
    finally:
        await runner.close()
    return events


class PluginOrderTest(unittest.TestCase):
    def test_denied(self):
        self.assertEqual(asyncio.run(run_probe(True)), ["guard"])

    def test_allowed(self):
        self.assertEqual(
            asyncio.run(run_probe(False)), ["guard", "observer", "executed"]
        )


if __name__ == "__main__":
    unittest.main()
