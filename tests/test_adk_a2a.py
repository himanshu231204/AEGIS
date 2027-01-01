"""Offline transport contract. No provider, credentials, network listener or agent grants."""

import unittest
from importlib.metadata import version

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_rest_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from google.adk.a2a.executor.a2a_agent_executor import A2aAgentExecutor
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import Workflow
from starlette.applications import Starlette
from starlette.testclient import TestClient


class AdapterTests(unittest.TestCase):
    def test_adk_a2a(self):
        self.assertEqual(version("google-adk"), "2.17.1")
        self.assertEqual(version("a2a-sdk"), "1.4.1")
        received = []

        def echo(node_input: str) -> str:
            received.append(node_input)
            return "pong"

        workflow = Workflow(name="probe", edges=[("START", echo)])
        runner = Runner(
            node=workflow, app_name="probe", session_service=InMemorySessionService()
        )
        card = AgentCard(
            capabilities=AgentCapabilities(streaming=False),
            name="probe",
            version="1.0",
            description="Offline probe",
            supported_interfaces=[
                AgentInterface(
                    url="https://probe.invalid",
                    protocol_binding="HTTP+JSON",
                    protocol_version="1.0",
                )
            ],
            skills=[
                AgentSkill(
                    id="probe.v1",
                    name="Probe",
                    description="Local echo",
                    tags=["offline"],
                )
            ],
            default_input_modes=["text/plain"],
            default_output_modes=["text/plain"],
        )
        handler = DefaultRequestHandler(
            A2aAgentExecutor(runner=runner), InMemoryTaskStore(), card
        )
        app = Starlette(
            routes=[*create_agent_card_routes(card), *create_rest_routes(handler)]
        )
        with TestClient(app, headers={"A2A-Version": "1.0"}) as http:
            directory = (
                http.get("/.well-known/agent-card.json").raise_for_status().json()
            )
            self.assertEqual(
                directory["supportedInterfaces"][0]["protocolVersion"], "1.0"
            )
            self.assertEqual(
                directory["supportedInterfaces"][0]["protocolBinding"], "HTTP+JSON"
            )
            task = (
                http.post(
                    "/message:send",
                    json={
                        "message": {
                            "messageId": "probe-1",
                            "role": "ROLE_USER",
                            "parts": [{"text": "ping"}],
                        }
                    },
                )
                .raise_for_status()
                .json()["task"]
            )
            self.assertEqual(received, ["ping"])
            self.assertEqual(task["status"]["state"], "TASK_STATE_COMPLETED")
            saved = http.get("/tasks/" + task["id"]).raise_for_status().json()
            self.assertEqual(
                (saved["id"], saved["contextId"]), (task["id"], task["contextId"])
            )
