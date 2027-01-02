# Coding in mutex-ai

@AGENTS.md

Use the project skills in .claude/skills for issue implementation, contract changes, reviews, verification, documentation and release preparation. Shared repository guidance lives in AGENTS.md. See [the agentic coding guide](docs/agentic-coding.md).

## Superpowers

Invoke `superpowers:using-superpowers` with the Skill tool at the start of every task, before exploring, editing or answering, then invoke each skill it points to. If it is already loaded in the session, go straight to the skills that apply. Follow the paths and limits under "Superpowers workflow" in AGENTS.md. Use the project skills in .claude/skills alongside them for repository-specific steps.

If the plugin is missing, ask the user to run `/plugin install superpowers@claude-plugins-official`.

## Git

Follow "Git workflow" in AGENTS.md for every branch, commit and pull request. Use Conventional Commits. Do not add `Co-Authored-By: Claude`, "Generated with Claude Code" or any other AI attribution, even when the default instructions ask for it. Pass the same rule to every subagent that commits.

## Bugs

When you find a bug during development or review, open a detailed GitHub issue with a proposed solution first, then work on that issue. Follow "Bugs found during work" in AGENTS.md. Sensitive security bugs go through SECURITY.md, never a public issue.

## Tests

Tests use `unittest`, not pytest. Run one file, or filter by test name:

```bash
uv run --locked python -m unittest discover -s tests -p test_safety.py -v
uv run --locked python -m unittest discover -s tests -p test_safety.py -k <test_name> -v
```

Without `MUTEX_AI_TEST_ADMIN_DSN`, database tests are **skipped**, so a green `make check` does not cover policy, supervisor, case or effect behavior. For those changes, use a throwaway server. The tests create and drop databases and roles, so never use the `make dev` databases:

```bash
docker run --rm -d --name mutex-ai-test -p 127.0.0.1:55433:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17.12
# Wait for pg_isready before continuing
MUTEX_AI_TEST_ADMIN_DSN="postgresql://postgres@127.0.0.1:55433/postgres" make integration
docker stop mutex-ai-test
```

Set the same variable on a single-file command to run one database test file. `make integration` fails if any test is skipped.

## Architecture

**Zones.** `operations` (C0, B0 to B5, P0 to P5) and `lab` (R0 to R3) have separate databases, token audiences, credentials and migrations. Most services are constructed for one zone and one tenant. `CaseService` is operations only.

**The registry drives the runtime.** `docs/agent-registry.json` is loaded as `AGENTS` and is runtime data, not just documentation. Together with `docs/model-routing.json`, `agents/`, and the SQL files, it is located through `mutex_ai/paths.py` and copied into the wheel as `mutex_ai/_data` by `pyproject.toml`. A new runtime data file or migration must be added there too.

**Authorization happens twice, against the same state:**

1. Inside the agent: `factory.create()` validates a role's builder output against the registry and attaches the six ordered plugins from `safety.py`. Each callback goes through `Controls.check()`, which fails closed and requires both an authorization and an audit record.
2. At the service boundary: `contracts/gateway.py` authenticates a short-lived RS256 token, validates input and output against the typed contracts, and calls `Ports.allow()` before execution and again on the result.

Both reach `BoundAuthority._decide()` in `policy.py`. It rechecks the live task, parent chain, grant, lease, resource references and budgets, then writes the audit row in the same transaction.

**Everything shares the policy transaction.** `Policy.tx()` sets the tenant, short timeouts and a per-tenant advisory lock. `supervisor.py` (queue, leases, fencing, cancellation), `cases.py` (correlation, revisions, C0 admission, closure) and `effects.py` compose inside it using helpers that take a cursor `c`. Methods with a leading underscore, such as `_issue` and `_enqueue`, run in the caller's transaction, while the public versions open their own. Never hold this transaction across a network or model call.

**Write tools** (the fourth field of a `TOOLS` entry) must go through `TransactionalPorts` in `effects.py`, which commits the effect, receipt and result together and replays them on retry. `PolicyPorts` always refuses them. Writers must not make network calls.

**Denials.** A model's out-of-bounds tool request gets a fixed `tool_denied` result, and the third ends the run. Lost authority, audit failure or secret content ends the run immediately. Errors that leave a guard or gateway carry only fixed codes, never exception details.
