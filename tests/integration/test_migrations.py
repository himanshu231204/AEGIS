"""Foundation acceptance checks. DB cases require a disposable PostgreSQL administrator."""

import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from mutex_ai.migrations import SQL, migrate, seed

DSN = os.getenv("MUTEX_AI_TEST_ADMIN_DSN")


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
