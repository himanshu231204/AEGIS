"""Print the CHANGELOG.md section for a version. Standard library only."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def notes(changelog: str, version: str) -> str:
    if re.search(r"\.dev\d+$", version):
        return "Development snapshot for packaging tests. Its changes are not final."
    _, found, rest = changelog.partition(f"\n## [{version}] - ")
    body = re.split(r"^(?:---|## .*)$", rest.partition("\n")[2], maxsplit=1, flags=re.M)
    text = body[0].strip()
    if not found or not text:
        raise ValueError(f"CHANGELOG.md has no notes for {version}")
    return text


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: release_notes.py VERSION", file=sys.stderr)
        return 2
    try:
        text = notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), sys.argv[1])
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
