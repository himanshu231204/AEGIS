"""Verify the deployed role instruction inventory against the registry."""

import unittest

from mutex_ai.contracts.models import AGENTS
from mutex_ai.paths import DATA


class InstructionTests(unittest.TestCase):
    def test_role_instruction_inventory(self):
        for zone, count in (("operations", 13), ("lab", 4)):
            root = DATA / "agents" / zone
            roles = [role for role in AGENTS.values() if role["zone"] == zone]
            self.assertEqual(len(roles), count)
            paths = {
                root
                / (r["id"].lower() + "_" + r["name"].lower().replace(" ", "_"))
                / "instruction.md"
                for r in roles
            }
            self.assertEqual(set(root.glob("*/instruction.md")), paths)
            for path in paths:
                with self.subTest(path=path):
                    self.assertTrue(path.read_text(encoding="utf-8").strip())
