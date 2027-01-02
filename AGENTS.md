# Working on mutex-ai

## Start here

- Read README.md, docs/development.md, docs/decisions.md and the relevant contract before editing.
- Use Python 3.12, uv and the checked-in lockfile. Run `make setup` in a trusted checkout. Run `make sync smoke` without installing Git hooks.
- Keep changes focused. Preserve unrelated edits. Never commit .env, .mutex-ai, private evidence, keys or generated local credentials.

## Coding assistants

Use the shared rules and companion skills in .agent/ and .claude/. CLAUDE.md imports this file. See docs/agentic-coding.md for setup and reviewer boundaries. Run make agent-config after changes to coding-assistant configuration. Keep personal overrides out of Git. Shared VS Code configuration lives in .vscode/; keep it offline by default, run make ide-config after changes, and follow docs/vscode.md.

## Superpowers workflow

- Use the Superpowers skills on every task. Start with using-superpowers, then load each skill that applies before acting: brainstorming for new behavior, systematic-debugging for bugs, test-driven-development for code and verification-before-completion before reporting success.
- Save specs in .superpowers/specs/ and plans in .superpowers/plans/, not the skills' default docs/superpowers/. See .superpowers/README.md.
- This file takes precedence over any skill. A skill never authorizes a commit, push, release or access to live systems.
- If the skills are not installed, say so and follow the same spec, plan, test and verify steps by hand.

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
