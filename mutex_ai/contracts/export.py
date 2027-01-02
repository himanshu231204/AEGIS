"""Write offline artifacts without credentials or provider connections."""

import json
from pathlib import Path

from .gateway import Gateway, create_app
from .tools import AGENTS, catalog


def export(folder):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for zone in ("operations", "lab"):
        app = create_app(Gateway(zone, "offline", "", None))
        tools = {
            t.name: t.model_dump(mode="json", by_alias=True, exclude_none=True)
            for a, r in AGENTS.items()
            if r["zone"] == zone
            for t in catalog(a)
        }
        for name, obj in [
            ("openapi", app.openapi()),
            ("mcp", {"tools": list(tools.values())}),
        ]:
            (out / f"{zone}.{name}.json").write_text(
                json.dumps(obj, sort_keys=True, indent=2) + "\n"
            )


if __name__ == "__main__":
    export("mutex_ai/contracts/generated")
