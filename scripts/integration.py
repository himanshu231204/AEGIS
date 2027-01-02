"""CI entry point. Never silently skip database or benchmark coverage."""

import os
import sys
import unittest
from pathlib import Path

if __name__ == "__main__":
    if (
        not os.environ.get("MUTEX_AI_TEST_ADMIN_DSN")
        or os.environ.get("MUTEX_AI_BENCHMARK") != "1"
    ):
        raise SystemExit("Disposable PostgreSQL and explicit benchmark opt-in required")
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    suite = unittest.defaultTestLoader.discover(
        str(root / "tests"), pattern="test_*.py", top_level_dir=str(root)
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or not result.testsRun:
        raise SystemExit(1)
