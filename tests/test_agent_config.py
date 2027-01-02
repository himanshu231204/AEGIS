"""Repository coding-assistant configuration regression tests."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.check_agent_config import REVIEWERS, ROOT, SKILLS, check


class AgentConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        config_paths = ["CLAUDE.md", ".claude/settings.json"]
        for folder in (".agent", ".claude"):
            config_paths.append(f"{folder}/rules/engineering.md")
            config_paths.extend(f"{folder}/skills/{name}/SKILL.md" for name in SKILLS)
            config_paths.extend(f"{folder}/agents/{name}.md" for name in REVIEWERS)
        for path in config_paths:
            dest = self.root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, dest)

    def test_checked_in_files(self):
        self.assertEqual(check(ROOT), [])

    def test_missing_skill(self):
        (self.root / ".agent/skills/implement-issue/SKILL.md").unlink()
        self.assertTrue(any("missing skills" in error for error in check(self.root)))

    def test_instruction_drift(self):
        path = self.root / ".claude/skills/update-docs/SKILL.md"
        path.write_text(path.read_text() + "\nDifferent instructions.\n")
        self.assertIn("update-docs: companion skills differ", check(self.root))

    def test_invalid_frontmatter(self):
        path = self.root / ".agent/agents/test-reviewer.md"
        path.write_text("---\nname: [\n---\nInstructions\n")
        self.assertTrue(check(self.root))

    def test_reviewer_cannot_gain_shell(self):
        path = self.root / ".claude/agents/security-reviewer.md"
        path.write_text(
            path.read_text().replace("Read, Grep, Glob", "Read, Grep, Glob, Bash")
        )
        self.assertTrue(
            any("reviewer must be read-only" in error for error in check(self.root))
        )

    def test_cannot_preapprove_tools(self):
        path = self.root / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["permissions"]["allow"] = ["Bash"]
        path.write_text(json.dumps(settings))
        self.assertTrue(
            any("expected deny rules only" in error for error in check(self.root))
        )

    def test_removed_private_path_rule(self):
        path = self.root / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["permissions"]["deny"].remove("Read(./.env)")
        path.write_text(json.dumps(settings))
        self.assertTrue(
            any("invalid deny rules" in error for error in check(self.root))
        )

    def test_malformed_settings(self):
        (self.root / ".claude/settings.json").write_text("{")
        self.assertTrue(check(self.root))


if __name__ == "__main__":
    unittest.main()
