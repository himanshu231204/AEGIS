"""Foundation acceptance checks. DB cases require a disposable PostgreSQL administrator."""

import io
import json
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from psycopg import sql
from psycopg.conninfo import make_conninfo
from pydantic import ValidationError

from mutex_ai.config import Settings
from mutex_ai.migrations import SQL, migrate, seed
from mutex_ai.paths import WORK
from mutex_ai.telemetry import Telemetry

DSN = os.getenv("MUTEX_AI_TEST_ADMIN_DSN")


class Foundation(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_offline(self):
        settings = Settings(_env_file=WORK / ".env.example")
        self.assertEqual(settings.profile, "offline")
        with self.assertRaises(PermissionError):
            settings.require_card("B1")
        for invalid in (
            {"zone": "test"},
            {"database_dsn": "unexpected"},
            {"timeout_seconds": 61},
            {"max_tools": -1},
            {"profile": "development"},
            {"model": "remote"},
        ):
            with self.assertRaises(ValidationError):
                Settings(**invalid)

    def test_identity_and_cards(self):
        config = {
            "profile": "development",
            "issuer": "https://operations.localhost",
            "audience": "mutex_ai:operations:agent",
            "database_dsn": "host=127.0.0.1 port=55431 dbname=mutex_ai_operations user=owner password=canary",
            "cards": {
                "B1": {
                    "url": "https://operations.localhost/B1/.well-known/agent-card.json",
                    "digest": "a" * 64,
                }
            },
        }
        settings = Settings(**config)
        self.assertEqual(settings.require_card("B1").digest, "a" * 64)
        self.assertNotIn("canary", repr(settings))
        for override in (
            {"zone": "lab"},
            {"issuer": "https://lab.localhost"},
            {"audience": "mutex_ai:lab:agent"},
            {"database_dsn": config["database_dsn"].replace("55431", "55432")},
            {"cards": {"R1": config["cards"]["B1"]}},
            {"cards": {"B1": {"url": "http://bad", "digest": "abc"}}},
        ):
            with self.assertRaises(ValidationError) as exc:
                Settings(**{**config, **override})
            self.assertNotIn("canary", str(exc.exception))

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


@unittest.skipUnless(DSN, "requires disposable PostgreSQL")
class MigrationTests(unittest.TestCase):
    def setUp(self):
        name = "test_" + uuid4().hex
        admin = psycopg.connect(DSN, autocommit=True)
        self.addCleanup(admin.close)
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        self.addCleanup(
            admin.execute, sql.SQL("DROP DATABASE {}").format(sql.Identifier(name))
        )
        self.db = psycopg.connect(make_conninfo(DSN, dbname=name), autocommit=True)
        self.addCleanup(self.db.close)

    def exercise(self, zone):
        db = self.db
        steps = 6 if zone == "operations" else 5
        self.assertEqual(len(migrate(db, zone, check=True)), steps)
        self.assertEqual(len(migrate(db, zone)), steps)
        self.assertEqual(migrate(db, zone), [])
        tid = seed(db, zone)
        self.assertEqual(tid, seed(db, zone))
        db.execute("SELECT set_config('mutex_ai.tenant_id',%s,false)", (str(tid),))
        for script in ("test_integrity.sql", "test_rls.sql"):
            db.execute((SQL / script).read_text())
        with self.assertRaises(ValueError):
            migrate(db, "operations" if zone == "lab" else "lab")
        db.execute(
            "UPDATE mutex_ai_meta.history SET digest='different' WHERE name='001_common'"
        )
        with self.assertRaises(ValueError):
            migrate(db, zone)

    def test_operations(self):
        self.exercise("operations")

    def test_lab(self):
        self.exercise("lab")

    def test_rollback(self):
        with (
            patch(
                "mutex_ai.migrations.plan",
                return_value=[
                    ("broken", "digest", "CREATE SCHEMA mutex_ai; SELECT 1/0")
                ],
            ),
            self.assertRaises(psycopg.errors.DivisionByZero),
        ):
            migrate(self.db, "lab")
        self.assertEqual(len(migrate(self.db, "lab")), 5)
