"""Validate repository-owned Antigravity and Claude Code configuration offline."""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {
    "implement-issue",
    "adk-role-change",
    "a2a-contract-change",
    "database-change",
    "review-change",
    "verify-change",
    "update-docs",
    "prepare-release",
}
REVIEWERS = {"architecture-reviewer", "security-reviewer", "test-reviewer"}
PRIVATE_PATHS = {
    "./.env",
    "./.env.*",
    "./.mutex-ai/**",
    "./.aegis/**",
    "./**/*.pem",
    "./**/*.key",
    "./**/*.p12",
    "./**/*.password",
    "./**/*.dump",
    "./**/*.sql.gz",
    "./.claude/settings.local.json",
    "./CLAUDE.local.md",
    "./.agent/local/**",
}
REVIEW_COMMANDS = {
    "git push *",
    "git tag *",
    "gh release create *",
    "uv publish *",
    "twine upload *",
    "git reset --hard *",
    "git clean *",
    "docker compose down *--volumes*",
    "docker compose down *-v*",
}


def read_frontmatter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("missing YAML frontmatter")
    end = lines.index("---", 1)
    meta = yaml.safe_load("\n".join(lines[1:end]))
    body = "\n".join(lines[end + 1 :]).strip()
    if not isinstance(meta, dict) or not body:
        raise ValueError("expected metadata mapping and nonempty instructions")
    if not isinstance(meta.get("description"), str) or not meta["description"].strip():
        raise ValueError("missing description")
    return meta, body


def check(root=ROOT):
    errors = []

    def require(predicate, message):
        if not predicate:
            errors.append(message)

    def read(path):
        try:
            return read_frontmatter(root / path)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{path}: {exc}")
            return {}, ""

    for config in (".agent", ".claude"):
        skills = {p.parent.name for p in (root / config / "skills").glob("*/SKILL.md")}
        reviewers = {p.stem for p in (root / config / "agents").glob("*.md")}
        require(
            skills == SKILLS,
            f"{config}: unexpected or missing skills {skills ^ SKILLS}",
        )
        require(
            reviewers == REVIEWERS,
            f"{config}: unexpected or missing reviewers {reviewers ^ REVIEWERS}",
        )

    for skill in sorted(SKILLS):
        pair = []
        for config in (".agent", ".claude"):
            path = f"{config}/skills/{skill}/SKILL.md"
            meta, body = read(path)
            require(meta.get("name") == skill, f"{path}: name must match directory")
            require(
                set(meta) == {"name", "description"},
                f"{path}: unexpected skill metadata",
            )
            pair.append((meta, body))
        require(pair[0] == pair[1], f"{skill}: companion skills differ")

    for reviewer in sorted(REVIEWERS):
        a_path = f".agent/agents/{reviewer}.md"
        c_path = f".claude/agents/{reviewer}.md"
        a, a_body = read(a_path)
        c, c_body = read(c_path)
        require(
            a.get("name") == c.get("name") == reviewer, f"{reviewer}: name mismatch"
        )
        require(
            a.get("description") == c.get("description") and a_body == c_body,
            f"{reviewer}: companion instructions differ",
        )
        require(
            set(a)
            == {
                "name",
                "description",
                "model",
                "mainAgent",
                "subagent",
                "commandExecutionPolicy",
                "tools",
            }
            and a.get("model") == "inherit"
            and a.get("mainAgent") is False
            and a.get("subagent") is True
            and a.get("commandExecutionPolicy") == "off"
            and a.get("tools") == ["read_file", "send_message"],
            f"{a_path}: reviewer must be read-only with command execution off",
        )
        require(
            set(c) == {"name", "description", "model", "tools"}
            and c.get("model") == "inherit"
            and c.get("tools") == "Read, Grep, Glob",
            f"{c_path}: reviewer must be read-only",
        )

    a_rules, a_body = read(".agent/rules/engineering.md")
    require(
        a_rules.get("trigger") == "always_on",
        ".agent: engineering rule must always apply",
    )
    try:
        require(
            (root / ".claude/rules/engineering.md").read_text().strip() == a_body,
            "engineering rules differ",
        )
        require(
            "@AGENTS.md" in (root / "CLAUDE.md").read_text().splitlines(),
            "CLAUDE.md must import AGENTS.md",
        )
        settings = json.loads((root / ".claude/settings.json").read_text())
        expected = {
            "deny": sorted(
                f"{tool}({path})" for tool in ("Read", "Edit") for path in PRIVATE_PATHS
            ),
            "ask": sorted(f"Bash({cmd})" for cmd in REVIEW_COMMANDS),
        }
        require(
            isinstance(settings, dict) and set(settings) == {"$schema", "permissions"},
            ".claude/settings.json: unexpected shared settings",
        )
        permissions = (
            settings.get("permissions", {}) if isinstance(settings, dict) else {}
        )
        require(
            isinstance(permissions, dict) and set(permissions) == {"deny", "ask"},
            ".claude/settings.json: expected deny and ask rules only",
        )
        for key, values in expected.items():
            actual = permissions.get(key) if isinstance(permissions, dict) else None
            require(
                isinstance(actual, list)
                and all(isinstance(v, str) for v in actual)
                and sorted(actual) == values,
                f".claude/settings.json: invalid {key} rules",
            )
    except (OSError, ValueError) as exc:
        errors.append(f"Claude rules/settings: {exc}")
    return errors


def main():
    errors = check()
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(
        f"Agent configurations valid: {len(SKILLS)} paired skills, {len(REVIEWERS)} paired reviewers, shared rules and permission settings"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
