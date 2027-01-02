"""Run existing offline verification commands and emit JSON command evidence.

Not a sandbox, integration runner, test result parser or release attestation.
"""

import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = (
    ("make", "check"),
    ("make", "smoke"),
    ("uv", "run", "--locked", "pre-commit", "run", "--all-files"),
)
OPT_INS = ("MUTEX_AI_TEST_ADMIN_DSN", "MUTEX_AI_FAILOVER_SSH", "MUTEX_AI_BENCHMARK")
MAKE_FLAGS = ("MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS")
EXCLUDED = (
    "database integration",
    "callback benchmarks",
    "independent-host recovery",
    "external model evaluation",
    "package build and dependency audit",
    "production qualification",
)


def git_context(root):
    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=root, stderr=subprocess.DEVNULL, text=True
        ).strip()

    try:
        return {
            "commit": git("rev-parse", "HEAD"),
            "dirty": bool(git("status", "--porcelain")),
        }
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}


def run_qa(root, environ, output):
    blockers = [name for name in OPT_INS if name in environ]
    if (root / ".env").exists() or (root / ".env").is_symlink():
        blockers.append(".env")
    report = {
        "schema_version": 1,
        "scope": "offline-development",
        "status": "blocked",
        "release_qualified": False,
        "excluded": list(EXCLUDED),
        "note": "Command exit codes only; inspect test output for skips and failures.",
        "checks": [],
        "blockers": blockers,
    }
    if blockers:
        print(json.dumps(report, indent=2), file=output)
        return 2

    report["revision"] = git_context(root)
    report["platform"] = platform.system()
    report["python"] = platform.python_version()
    # Flags such as -i from a parent make would hide failures in the nested checks.
    env = {k: v for k, v in environ.items() if k not in MAKE_FLAGS}
    env["UV_OFFLINE"] = "1"
    for command in COMMANDS:
        start = time.monotonic()
        try:
            result = subprocess.run(
                command,
                cwd=root,
                env=env,
                stdout=sys.stderr,
                stderr=sys.stderr,
                check=False,
            )
            code = result.returncode
            status = "pass" if code == 0 else "fail"
        except OSError:
            code = None
            status = "error"
        report["checks"].append(
            {
                "command": list(command),
                "status": status,
                "exit_code": code,
                "duration_ms": round((time.monotonic() - start) * 1000),
            }
        )
    passed = all(check["status"] == "pass" for check in report["checks"])
    report["status"] = "pass" if passed else "fail"
    print(json.dumps(report, indent=2), file=output)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(run_qa(ROOT, os.environ, sys.stdout))
