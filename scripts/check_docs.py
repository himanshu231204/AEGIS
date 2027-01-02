"""Check repository Markdown without fetching external resources."""

import ast
import posixpath
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
HANDBOOK = "docs/README.md"
CONFIG = "docs/configuration-reference.md"
REQUIRED = {
    f"docs/{name}.md"
    for name in """
    README roadmap production-readiness threat-model deployment secrets-management
    disaster-recovery incident-response data-governance observability slo-sla
    release-process testing-strategy troubleshooting configuration-reference
    dependency-security governance glossary
    """.split()
}
LINK = re.compile(r'\]\(\s*(<[^>]+>|(?:[^\s()]|\([^()]*\))+)(?:\s+"[^"]*")?\s*\)')
REFERENCE = re.compile(r"^ {0,3}\[[^]]+\]:\s*(<[^>]+>|\S+)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+)")


def add_anchor(label: str, anchors: set[str]) -> str:
    """Record and return the unique GitHub-style anchor for a heading."""
    slug = re.sub(r"[^\w -]", "", label.strip().lower()).replace(" ", "-")
    anchor = slug
    suffix = 0
    while anchor in anchors:
        suffix += 1
        anchor = f"{slug}-{suffix}"
    anchors.add(anchor)
    return anchor


def parse(name: str, content: str, errors: list[str]):
    anchors = set()
    links = []
    fence = ""
    titles = 0
    for number, line in enumerate(content.splitlines(), 1):
        if fence:
            if re.fullmatch(
                r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line
            ):
                fence = ""
            continue
        if match := FENCE.match(line):
            fence = match[1]
            continue
        if match := HEADING.match(line):
            titles += match[1] == "#"
            label = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", match[2])
            add_anchor(label, anchors)
        line = re.sub(r"(`+).*?\1", "", line)
        links.extend((number, m[1]) for m in LINK.finditer(line))
        if match := REFERENCE.match(line):
            links.append((number, match[1]))
    if fence:
        errors.append(f"{name}: unclosed code fence")
    if name.startswith("docs/") and titles != 1:
        errors.append(f"{name}: expected one top-level heading, found {titles}")
    return anchors, links


def check_links(pages: dict[str, str], files: set[str], errors: list[str]) -> set[str]:
    parsed = {name: parse(name, body, errors) for name, body in pages.items()}
    directories = {str(p) for name in files for p in PurePosixPath(name).parents}
    indexed = set()
    for name, (_, links) in parsed.items():
        for line, raw in links:
            where = f"{name}:{line}"
            try:
                url = urlsplit(raw.strip("<>"))
            except ValueError:
                errors.append(f"{where}: invalid URL {raw}")
                continue
            if url.scheme in {"http", "https", "mailto"}:
                continue
            path = unquote(url.path)
            if url.scheme or url.netloc or path.startswith("/") or "\\" in path:
                errors.append(f"{where}: use a repository-relative path for {raw}")
                continue
            dest = (
                posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
                if path
                else name
            )
            if dest not in files and dest not in directories:
                errors.append(f"{where}: missing target {raw}")
            elif (
                dest in parsed
                and url.fragment
                and unquote(url.fragment) not in parsed[dest][0]
            ):
                errors.append(f"{where}: missing heading {raw}")
            if name == HANDBOOK:
                indexed.add(dest)
    return indexed


def check_settings(source: str, reference: str, errors: list[str]) -> None:
    settings = next(
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.ClassDef) and node.name == "Settings"
    )
    expected = {
        "MUTEX_AI_" + node.target.id.upper()
        for node in settings.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    table = reference.partition("## Runtime settings")[2].split("\n## ", 1)[0]
    documented = re.findall(r"^\| (MUTEX_AI_\w+) \|", table, re.M)
    if sorted(expected) != sorted(documented):
        errors.append(
            f"{CONFIG}: check missing, extra or duplicate runtime keys: "
            f"{sorted(expected.symmetric_difference(documented) | {key for key in documented if documented.count(key) > 1})}"
        )


def check_handbook(pages: dict[str, str], files: set[str]) -> list[str]:
    errors = [f"{p}: missing required page" for p in sorted(REQUIRED - pages.keys())]
    indexed = check_links(pages, files, errors)
    for name in pages:
        if name.startswith("docs/") and name != HANDBOOK and name not in indexed:
            errors.append(f"{name}: add a link in {HANDBOOK}")
    return errors


def main() -> int:
    tracked = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    files = {p for p in tracked if p and (ROOT / p).is_file()}
    pages = {
        p: (ROOT / p).read_text(encoding="utf-8")
        for p in sorted(files)
        if p.endswith(".md")
    }
    errors = check_handbook(pages, files)
    check_settings(
        (ROOT / "mutex_ai/config.py").read_text(encoding="utf-8"),
        pages.get(CONFIG, ""),
        errors,
    )
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(
        f"Validated {len(pages)} Markdown files, handbook coverage and runtime setting names."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
