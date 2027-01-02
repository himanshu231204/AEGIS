"""Detect role drift in the architecture and team tables."""

import re
import unittest
from pathlib import Path

from mutex_ai.contracts.models import AGENTS, REGISTRY

DOCS = Path(__file__).resolve().parents[1] / "docs"


class RegistryTests(unittest.TestCase):
    def test_rosters(self):
        self.assertEqual(len(AGENTS), 17)
        self.assertEqual(len(REGISTRY), 17)
        for file in ("architecture.md", "teams.md"):
            rows = {}
            for line in (DOCS / file).read_text().splitlines():
                if line.startswith("| "):
                    fields = [field.strip() for field in line.split("|")]
                    rows[fields[1]] = fields[2]
            for prefix, team in zip(
                "CBPR", ("Coordination", "Blue", "Purple", "Red"), strict=True
            ):
                with self.subTest(file=file, team=team):
                    self.assertEqual(
                        rows[team].split(", "),
                        [
                            code + " " + a["name"]
                            for code, a in AGENTS.items()
                            if code.startswith(prefix)
                        ],
                    )

    def test_a2a_graph(self):
        self.assertEqual(len({a["skill"] for a in AGENTS.values()}), 17)
        seen = set()

        def visit(role, zone):
            self.assertNotIn(role, seen)
            seen.add(role)
            agent = AGENTS[role]
            self.assertEqual(agent["zone"], zone)
            self.assertEqual(agent["skill"], f"mutex_ai.{role.lower()}.v1")
            for child in agent["delegates"]:
                visit(child, zone)

        visit("C0", "operations")
        visit("R0", "lab")
        self.assertEqual(seen, set(AGENTS))
        graph = (
            (DOCS / "a2a.md").read_text().split("flowchart TD", 1)[1].split("```", 1)[0]
        )
        edges = re.findall(r"([CBPR]\d)(?:\[[^\]]*\])? --> ([CBPR]\d)", graph)
        self.assertCountEqual(
            edges,
            [
                (parent, child)
                for parent, a in AGENTS.items()
                for child in a["delegates"]
            ],
        )
