"""Offline checks for configuration and dependency files that can drift."""

import tomllib
from pathlib import Path

import yaml
from packaging.requirements import Requirement

root = Path(__file__).resolve().parents[1]


def requirements(lines):
    return {
        Requirement(line.strip())
        for line in lines
        if line.strip() and not line.startswith(("#", "-r"))
    }


def main():
    project = tomllib.loads((root / "pyproject.toml").read_text())
    pins = set()
    for folder in ("mutex_ai/contracts", "mutex_ai"):
        pins.update(
            requirements((root / folder / "requirements.txt").read_text().splitlines())
        )
    if requirements(project["project"]["dependencies"]) != pins:
        raise SystemExit(
            "Direct runtime dependencies differ from the compatibility requirements"
        )
    for path in [
        *root.glob(".github/**/*.yml"),
        root / "compose.yaml",
        root / ".pre-commit-config.yaml",
    ]:
        if not isinstance(yaml.safe_load(path.read_text()), dict):
            raise SystemExit(f"Expected a mapping in {path.name}")


if __name__ == "__main__":
    main()
