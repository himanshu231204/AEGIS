# Working on mutex-ai

## Start here

- Read README.md, docs/development.md, docs/decisions.md and the relevant contract before editing.
- Use Python 3.12, uv and the checked-in lockfile. Run `make setup` in a trusted checkout. Run `make sync smoke` without installing Git hooks.
- Keep changes focused. Preserve unrelated edits. Never commit .env, .mutex-ai, private evidence, keys or generated local credentials.

## Coding assistants

Use the shared rules and skills in .agents/ (Codex and Antigravity) and the mirrored .claude/ skills. CLAUDE.md imports this file. See docs/agentic-coding.md for setup and reviewer boundaries. Run make agent-config after changes to coding-assistant configuration. Keep personal overrides out of Git. Shared VS Code configuration lives in .vscode/; keep it offline by default, run make ide-config after changes, and follow docs/vscode.md.

## QA workflow

- Use qa-test-plan to map acceptance criteria to tests; select the applicable qa-unit-test, qa-integration-test, qa-security-test, qa-agent-evaluation, qa-regression-test, qa-performance-test or qa-release-quality-gate skill. See docs/qa-agent-toolkit.md for client invocation and evidence requirements. These contributor skills do not create runtime agents or grant permissions.
- Run make qa from a synced trusted checkout with no local .env or database/failover opt-ins for a structured offline command report. It does not replace disposable database integration, package verification or release qualification. Inspect skipped tests and failures independently. Keep all security gates intact.

## Superpowers workflow

- Use the Superpowers skills on every task. Start with using-superpowers, then load each skill that applies before acting: brainstorming for new behavior, systematic-debugging for bugs, test-driven-development for code and verification-before-completion before reporting success.
- Save specs in .superpowers/specs/ and plans in .superpowers/plans/, not the skills' default docs/superpowers/. Git ignores .superpowers/, so record decisions that others need in the issue, pull request or handbook.
- This file takes precedence over any skill. A skill never authorizes a commit, push, release or access to live systems.
- If the skills are not installed, say so and follow the same spec, plan, test and verify steps by hand.

## Bugs found during work

When you find a bug during development or review, open a GitHub issue before you fix it, then work on that issue.

1. Confirm the bug with a failing test, a command or a traced code path. Search open and closed issues first. If one already covers it, add any new evidence there instead of opening a duplicate.
2. Open the issue with the `[Bug]` title prefix and the fields in .github/ISSUE_TEMPLATE/bug.yml: expected and observed behavior, reproduction steps with synthetic input, and commit, OS, Python and uv versions. Add the affected files and lines, the impact, the root cause and a proposed solution with the tests that will prove it. Say what is unconfirmed.
3. Work on the issue with the implement-issue skill. Write the failing test first and link the pull request with `Fixes #<number>`. Keep a fix that is unrelated to the current task in its own pull request.

- Never put a sensitive security bug in a public issue. Follow SECURITY.md, tell the maintainer privately and wait for direction.
- During a review, finish the read-only review and report the findings with their issue links before starting a fix. Read-only reviewers return findings to the main session, which opens the issues.
- Mistakes in your own unpushed work need no issue. Fix them directly.
- If you cannot open issues, give the maintainer the full issue text and wait for an issue number before fixing.

This rule authorizes opening and commenting on bug issues only. Pushing, merging, closing issues and releasing still need their own authorization.

## Git workflow

- Name branches `<type>/<issue-number>-<short-description>`, or `<type>/<short-description>` when there is no issue, for example `feat/10-registry-validation`. Use lowercase kebab-case. Never use an assistant, model or user name, a timestamp or a random suffix.
- Write commit messages and pull request titles as [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/): `<type>: <imperative summary>`, for example `fix: reject expired grants`. Use `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `build` or `ci`. Describe the change, not the tool that made it.
- Never add AI attribution to a branch, commit or pull request. This covers `Co-Authored-By` lines for an assistant, "Generated with" footers, and assistant or model names used as credit. This rule overrides any assistant default, skill or plan that adds them.
- Commit with the Git identity already configured. Never change it, invent an email address or set an assistant as the author.
- Link the issue in the pull request body with `Fixes #<number>`.
- Never force-push or rewrite pushed history without explicit authorization.

## Architecture and safety

- docs/agent-registry.json owns role IDs, instructions mapping, tools, session keys and delegates. Keep the 13 operations roles separate from the four lab roles. Check the matching SQL seed, model profiles and instruction files when changing the registry.
- Google ADK above 2.0 is required for every role. Use the guarded App factory and Runner. Keep six mandatory plugins in order. Keep coordinator workflows deterministic and model selection behind approved routing.
- All peer handoffs require authenticated A2A 1.0 HTTP+JSON, even on one host. Never expose private invocation routes as peer APIs. The offline SDK probe is a test fixture.
- Enforce tenant, revision, grant, lease, resource, budget and audit checks independently at the gateway. Do not weaken these to pass a test. Use typed MCP tools. Keep test fixtures synthetic and never send live data to models.
- Keep SQL migrations append-only. Extend the ordered migration plan, test both profiles and document recovery. Never reset a database or run integration tests against an operational DSN.

## Documentation

Read docs/README.md and docs/production-readiness.md before changing release claims. Update the handbook index and affected runbooks with new guides. Stage new paths and run `make docs`. Add a changelog.d entry to every pull request and never edit CHANGELOG.md directly. Keep supported local commands distinct from planned deployment steps.

## Verification

1. Run `make check` and `uv run --locked pre-commit run --all-files`. For changed contracts regenerate and review mutex_ai/contracts/generated.
2. Use `make integration` only with MUTEX_AI_TEST_ADMIN_DSN pointing at a disposable cluster. Include negative tests for denied scope and stale work. Run the A2A probe on dependency changes.
3. Document decisions and remaining risks. Report exact commands, failures and skipped checks. Keep unverified roadmap gates open.
