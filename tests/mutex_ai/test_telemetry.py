"""Offline telemetry and redaction checks."""

import io
import json
import os
import unittest
from unittest.mock import patch

from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from mutex_ai.config import Settings
from mutex_ai.telemetry import Telemetry


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_trace_and_redaction(self):
        exporter = InMemorySpanExporter()
        stream = io.StringIO()
        telemetry = Telemetry(Settings(), stream, exporter)
        self.addCleanup(telemetry.close)
        with telemetry.operation("check"):
            pass
        with self.assertRaises(RuntimeError), telemetry.operation("migrate"):
            raise RuntimeError("canary")
        logs = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([item["outcome"] for item in logs], ["ok", "failed"])
        for log, span in zip(logs, exporter.get_finished_spans(), strict=True):
            self.assertEqual(log["trace_id"], f"{span.context.trace_id:032x}")
            self.assertNotIn("canary", span.to_json() + stream.getvalue())
