"""Validate repository IDE settings and catch unsafe or stale configuration."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.check_ide_config import FILES, ROOT, tracked_files, validate


class IDEConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".vscode").mkdir()
        for name in FILES:
            shutil.copyfile(ROOT / ".vscode" / name, self.root / ".vscode" / name)
        shutil.copyfile(ROOT / "Makefile", self.root / "Makefile")

    def modify(self, name, change):
        path = self.root / ".vscode" / name
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))

    def test_committed_configuration(self):
        self.assertEqual(validate(ROOT), [])
        self.assertEqual(tracked_files(ROOT), [])

    def test_malformed_json(self):
        (self.root / ".vscode/settings.json").write_text("{")
        self.assertTrue(validate(self.root))

    def test_no_auto_tasks(self):
        self.modify(
            "tasks.json",
            lambda x: x["tasks"][0]["runOptions"].update(runOn="folderOpen"),
        )
        self.assertTrue(any("task must be manual" in e for e in validate(self.root)))

    def test_no_dsn_in_tasks(self):
        self.modify(
            "tasks.json",
            lambda x: x["options"]["env"].update(MUTEX_AI_TEST_ADMIN_DSN="forbidden"),
        )
        self.assertTrue(any("offline environment" in e for e in validate(self.root)))

    def test_no_dsn_in_debugger(self):
        self.modify(
            "launch.json",
            lambda x: x["configurations"][0]["env"].update(
                MUTEX_AI_TEST_ADMIN_DSN="forbidden"
            ),
        )
        self.assertTrue(any("offline launch" in e for e in validate(self.root)))

    def test_no_credential_in_offline_env(self):
        path = self.root / ".vscode/offline.env"
        path.write_text(path.read_text() + "UNEXPECTED_PRIVATE_SETTING=forbidden\n")
        self.assertTrue(
            any("non-secret offline defaults" in e for e in validate(self.root))
        )

    def test_unknown_task_target(self):
        self.modify("tasks.json", lambda x: x["tasks"][0].update(args=["not-a-target"]))
        self.assertTrue(
            any("unsupported Make target" in e for e in validate(self.root))
        )

    def test_no_auto_debug_hooks(self):
        self.modify(
            "launch.json",
            lambda x: x["configurations"][0].update(preLaunchTask="unexpected"),
        )
        self.assertTrue(any("offline launch" in e for e in validate(self.root)))

    def test_missing_make_target(self):
        path = self.root / "Makefile"
        path.write_text(path.read_text().replace("agent-config:\n", "renamed:\n"))
        self.assertTrue(
            any("Make target does not exist" in e for e in validate(self.root))
        )


if __name__ == "__main__":
    unittest.main()
