"""Check changelog entry files, and that a pull request adds one for its author.

Runs offline with the standard library. Entry types come from pyproject.toml,
because Towncrier would silently drop a type it does not know.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = "changelog.d"
SUPPORT = {"README.md", "_template.md"}
CREDIT = re.compile(r"\(@([A-Za-z0-9-]+)\)\s*$")


def entry_types() -> list[str]:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return [kind["name"].lower() for kind in config["tool"]["towncrier"]["type"]]


def check_entries(entries: dict[str, str], types: list[str]) -> list[str]:
    """Return an error for each misnamed, empty or uncredited entry."""
    valid = re.compile(rf"[^/.][^/]*\.({'|'.join(types)})(\.[0-9]+)?\.md")
    errors = []
    for name, text in sorted(entries.items()):
        where = f"{DIRECTORY}/{name}"
        if not valid.fullmatch(name):
            errors.append(
                f"{where}: name it <short-name>.<type>.md, "
                f"where <type> is one of: {', '.join(types)}"
            )
        elif not CREDIT.sub("", text).strip() or not CREDIT.search(text):
            errors.append(
                f"{where}: describe the change and end with (@github-username)"
            )
    return errors


def credits_author(entries: dict[str, str], author: str) -> bool:
    found = (CREDIT.search(text) for text in entries.values())
    return any(match and match[1].lower() == author.lower() for match in found)


def added_since(base: str) -> set[str]:
    command = ["git", "diff", "-z", "--no-renames", "--diff-filter=A", "--name-only"]
    output = subprocess.check_output(
        [*command, f"{base}...HEAD", "--", f"{DIRECTORY}/"], cwd=ROOT, text=True
    )
    return {path.removeprefix(f"{DIRECTORY}/") for path in output.split("\0") if path}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="require an entry added since this commit")
    parser.add_argument("--author", help="GitHub username the new entry must credit")
    args = parser.parse_args()
    if bool(args.base) != bool(args.author):
        parser.error("use --base and --author together")

    folder = ROOT / DIRECTORY
    entries = {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
        for path in folder.rglob("*")
        if path.is_file() and path.relative_to(folder).as_posix() not in SUPPORT
    }
    errors = check_entries(entries, entry_types())
    if args.base:
        new = {name: entries[name] for name in added_since(args.base) & entries.keys()}
        if not credits_author(new, args.author):
            errors.append(
                f"Add {DIRECTORY}/<short-name>.<type>.md that describes this change "
                f"and ends with (@{args.author}). See {DIRECTORY}/README.md."
            )
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Validated {len(entries)} changelog entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
