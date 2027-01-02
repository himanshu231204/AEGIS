"""Offline QA runner tests; commands are never executed by these unit tests."""

import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.qa import COMMANDS, run_qa


class QARunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    @patch("scripts.qa.subprocess.run")
    def test_success_records_order_and_limitations(self, execute):
        execute.return_value = subprocess.CompletedProcess([], 0)
        output = io.StringIO()
        with patch(
            "scripts.qa.git_context", return_value={"commit": "abc", "dirty": True}
        ):
            self.assertEqual(run_qa(self.root, {}, output), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["scope"], "offline-development")
        self.assertEqual(report["status"], "pass")
        self.assertFalse(report["release_qualified"])
        self.assertEqual(report["revision"], {"commit": "abc", "dirty": True})
        self.assertEqual(
            [item["command"] for item in report["checks"]], [list(c) for c in COMMANDS]
        )
        self.assertEqual(execute.call_count, len(COMMANDS))
        for call in execute.call_args_list:
            self.assertEqual(call.kwargs["env"]["UV_OFFLINE"], "1")
            self.assertEqual(call.kwargs["cwd"], self.root)
            self.assertNotIn("shell", call.kwargs)
        self.assertIn("database integration", report["excluded"])

    @patch("scripts.qa.subprocess.run")
    def test_failure_runs_remaining_checks_and_is_not_pass(self, execute):
        execute.side_effect = [
            subprocess.CompletedProcess([], 2),
            subprocess.CompletedProcess([], 0),
            subprocess.CompletedProcess([], 0),
        ]
        output = io.StringIO()
        with patch("scripts.qa.git_context", return_value={}):
            self.assertEqual(run_qa(self.root, {}, output), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "fail")
        self.assertEqual([item["exit_code"] for item in report["checks"]], [2, 0, 0])

    @patch("scripts.qa.subprocess.run")
    def test_parent_make_flags_do_not_reach_checks(self, execute):
        execute.return_value = subprocess.CompletedProcess([], 0)
        environ = {
            "MAKEFLAGS": "i",
            "MFLAGS": "-i",
            "GNUMAKEFLAGS": "-i",
            "PATH": "/synthetic",
        }
        with patch("scripts.qa.git_context", return_value={}):
            self.assertEqual(run_qa(self.root, environ, io.StringIO()), 0)
        self.assertEqual(execute.call_count, len(COMMANDS))
        for call in execute.call_args_list:
            self.assertEqual(
                call.kwargs["env"], {"PATH": "/synthetic", "UV_OFFLINE": "1"}
            )

    @patch("scripts.qa.subprocess.run")
    def test_launch_failure_is_reported_without_leaking_error(self, execute):
        execute.side_effect = OSError("secret-canary")
        output = io.StringIO()
        with patch("scripts.qa.git_context", return_value={}):
            self.assertEqual(run_qa(self.root, {}, output), 1)
        self.assertNotIn("secret-canary", output.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["checks"][0]["status"], "error")
        self.assertIsNone(report["checks"][0]["exit_code"])

    @patch("scripts.qa.subprocess.run")
    def test_disallows_database_and_failover_opt_ins(self, execute):
        for name in (
            "MUTEX_AI_TEST_ADMIN_DSN",
            "MUTEX_AI_FAILOVER_SSH",
            "MUTEX_AI_BENCHMARK",
        ):
            with self.subTest(name=name):
                output = io.StringIO()
                self.assertEqual(run_qa(self.root, {name: "secret-canary"}, output), 2)
                report = json.loads(output.getvalue())
                self.assertEqual(report["status"], "blocked")
                self.assertIn(name, report["blockers"])
                self.assertNotIn("secret-canary", output.getvalue())
        execute.assert_not_called()

    @patch("scripts.qa.subprocess.run")
    def test_disallows_local_env_without_reading_it(self, execute):
        (self.root / ".env").write_text("secret-canary")
        output = io.StringIO()
        self.assertEqual(run_qa(self.root, {}, output), 2)
        self.assertEqual(json.loads(output.getvalue())["status"], "blocked")
        self.assertNotIn("secret-canary", output.getvalue())
        execute.assert_not_called()
