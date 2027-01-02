"""Install the built wheel in a clean environment and test it outside the checkout."""

import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE = """
import importlib, pkgutil
import mutex_ai
from mutex_ai.contracts.models import AGENTS
from mutex_ai.factory import PROFILES
from mutex_ai.migrations import SQL, plan
from mutex_ai.paths import DATA, INSTALLED, WORK
assert INSTALLED and DATA.is_relative_to(mutex_ai.__path__[0])
assert not WORK.is_relative_to(mutex_ai.__path__[0])
for module in pkgutil.walk_packages(mutex_ai.__path__, "mutex_ai."):
    if not module.name.endswith("__main__"):
        importlib.import_module(module.name)
assert len(AGENTS) == 17 and PROFILES
assert len(plan("operations")) == 6 and len(plan("lab")) == 5
for role in AGENTS.values():
    name = role["id"].lower() + "_" + role["name"].lower().replace(" ", "_")
    assert (DATA / "agents" / role["zone"] / name / "instruction.md").read_text().strip()
for zone in ("operations", "lab"):
    assert (SQL / f"seed_{zone}.sql").is_file()
"""


def main() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    tag = sys.argv[1] if len(sys.argv) > 1 else None
    if tag is not None and tag != "v" + version:
        raise SystemExit(f"tag {tag} does not match version {version}")
    wheels = list((ROOT / "dist").glob("*.whl"))
    if len(wheels) != 1 or not wheels[0].name.startswith(f"mutex_ai-{version}-"):
        raise SystemExit("expected one wheel for the current version in dist")
    names = zipfile.ZipFile(wheels[0]).namelist()
    top = {name.split("/")[0] for name in names}
    if top != {"mutex_ai", f"mutex_ai-{version}.dist-info"}:
        raise SystemExit(f"unexpected top-level paths: {sorted(top)}")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        python = work / "venv/bin/python"
        constraints = work / "constraints.txt"

        def run(*args: object) -> None:
            subprocess.run([str(a) for a in args], cwd=work, check=True)

        # Use the reviewed versions from uv.lock for dependencies.
        run(
            *("uv", "export", "--project", ROOT, "--locked", "--no-dev", "--quiet"),
            *("--no-hashes", "--no-emit-project", "--output-file", constraints),
        )
        run("uv", "venv", "--quiet", "--python", "3.12", "venv")
        run(
            *("uv", "pip", "install", "--quiet", "--python", python),
            *("--constraints", constraints, wheels[0]),
        )
        run(python, "-c", PROBE)
        run(python, "-m", "mutex_ai", "check")
        shutil.copytree(ROOT / "tests", work / "tests")
        for pattern in ("test_safety.py", "test_adk_a2a.py"):
            run(python, "-m", "unittest", "discover", "-s", "tests", "-p", pattern)


if __name__ == "__main__":
    main()
