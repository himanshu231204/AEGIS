"""Offline configuration checks."""

import os
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from mutex_ai.config import Settings
from mutex_ai.paths import WORK


class ConfigTests(unittest.TestCase):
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
