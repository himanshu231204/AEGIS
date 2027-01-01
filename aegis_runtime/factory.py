"""Build an ADK App from a trusted role-specific builder."""

import json
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.apps.app import App
from google.adk.runners import Runner
from google.adk.workflow import Workflow

from contracts.models import AGENTS
from contracts.tools import TOOLS

from .safety import REQUIRED, Authority, Controls, confirmed

ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "docs/model-routing.json").read_text())["profiles"]


async def create(role_id: str, *, zone: str, authority: Authority, builder) -> App:
    role = AGENTS.get(role_id)
    if not role or role["zone"] != zone or not set(role["tools"]) <= TOOLS.keys():
        raise ValueError("invalid registry binding")
    if not all(
        callable(getattr(authority, k, None)) for k in ("ready", "authorize", "audit")
    ):
        raise ValueError("missing safety services")
    if not await confirmed(authority.ready, zone, role_id):
        raise RuntimeError("safety services unavailable")
    routes = [
        "openai/" + p["alias"]
        for p in PROFILES
        if p["zone"] == zone and role_id in p["agents"]
    ]
    if len(routes) != int(role["kind"] == "llm"):
        raise ValueError("invalid profile")
    route = routes[0] if routes else None
    name = role_id.lower() + "_" + role["name"].lower().replace(" ", "_")
    text = (
        (ROOT / "agents" / zone / name / "instruction.md")
        .read_text(encoding="utf-8")
        .strip()
    )
    if not text:
        raise ValueError("missing instructions")
    root = builder(role_id, text, route)
    if route:
        if (
            not isinstance(root, LlmAgent)
            or root.sub_agents
            or root.code_executor
            or root.instruction != text
        ):
            raise ValueError("invalid specialist")
        if getattr(root.model, "model", None) != route:
            raise ValueError("wrong model")
        allowed = {v for t in role["tools"] for v in (t, t.replace(".", "_"))}
        for tool in root.tools:
            if getattr(tool, "name", getattr(tool, "__name__", None)) not in allowed:
                raise ValueError("unregistered tool")
    elif not isinstance(root, Workflow):
        raise ValueError("deterministic roles require a workflow")
    controls = Controls(
        role_id,
        zone,
        name,
        authority,
        route,
        root,
        frozenset(role["tools"]),
        frozenset(role["session_keys"]),
    )
    app = App(
        name=name, root_agent=root, plugins=[plugin(controls) for plugin in REQUIRED]
    )
    validate(app)
    return app


def validate(app):
    if tuple(type(p) for p in app.plugins) != REQUIRED or len(REQUIRED) != 6:
        raise ValueError("missing or reordered safety plugins")
    controls = app.plugins[0].controls
    if (
        controls.root is not app.root_agent
        or controls.app != app.name
        or any(p.controls is not controls for p in app.plugins)
    ):
        raise ValueError("mismatched guard bindings")


def guarded_runner(app, session_service):
    validate(app)
    return Runner(app=app, session_service=session_service)
