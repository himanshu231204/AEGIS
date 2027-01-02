# mutex-ai development guide

For quick setup and everyday commands start with [DEVELOPMENT.md](../DEVELOPMENT.md). This guide has the details.

Use a trusted Git checkout, Python 3.12, uv (tested with 0.13.15), GNU Make and OpenSSL. Docker Compose v2 with `up --wait` is needed for local database services. Commands target Linux, macOS and WSL. Use a POSIX environment for the signed-file connector.

## Start without cloud credentials

```sh
make setup
make check
```

Setup syncs the locked environment, checks installed distributions, installs repository-local pre-commit hooks and runs a local ADK/A2A probe. To skip hook installation use `make sync smoke`. Run `uv run --locked pre-commit uninstall` to remove the hook. The first sync downloads packages. With Python and dependencies cached, set UV_OFFLINE=1 to prevent package downloads.

For Google ADK skills in your coding assistant, follow the [coding-agent setup](agentic-coding.md#google-adk-coding-skills). The runtime and CI use the Python ADK CLI from the locked environment. Run `uv run --locked adk --version` to inspect this checkout.

The [interoperability test](../tests/adk/test_adk_a2a.py) submits a message through a Starlette test client using A2A 1.0 HTTP+JSON, checks the actual ADK workflow input and retrieves the completed task. It uses no production tools. The next milestone is an authenticated C0 → B0 → B1 investigation with durable sessions.

## Development databases

```sh
make dev
make status
make down
```

`make dev` includes setup, generates separate random password files under ignored .mutex-ai, starts two databases, waits for readiness, migrates and seeds synthetic tenants. Each PostgreSQL 17 service uses its own network, volume and password. The development owner account has administrative privileges. Never supply these credentials to application agents.

| Zone | Loopback port | Database | Seeded roles |
| --- | ---: | --- | ---: |
| operations | 55431 | mutex_ai_operations | 13 |
| lab | 55432 | mutex_ai_lab | 4 |

If you ran the databases before the project was renamed, run `docker compose -p aegis-dev down` first. The old containers use the same ports. The old volumes are kept but no longer used. If you already ran them as `mutex-ai-dev` before the schemas were renamed in [D36](decisions.md), run `docker compose down --volumes` once to delete those synthetic databases, then run `make dev`.

Use `make up`, `make migrate`, `make seed` and `make status` for separate steps. For one zone use `uv run --locked python -m mutex_ai status --zone lab`. Status returns a failure for pending or inconsistent migrations. Keep the two password files while their volumes exist. Stopping with `make down` preserves data. To recover a stopped environment, rerun `make dev`. If authentication fails after a password file was lost, restore the original local secret or restore the corresponding database backup into a new environment.

The [migration runner](../mutex_ai/migrations.py) takes a transaction advisory lock, verifies zone and history, strips each reviewed outer SQL transaction wrapper and commits the schema and ledger atomically. Existing unmanaged databases are rejected. Take a backup before changes and restore it to a separate fresh cluster if rollback is necessary. Never rewrite a shipped migration. Append a new numbered SQL file and update the plan and tests. Tenant seeding is a separate idempotent development step.

## Profiles and telemetry

The default offline profile accepts no DSN, issuer, audience or peers. Optionally copy .env.example to .env and validate it with `uv run --locked python -m mutex_ai check`. Environment values take precedence. The database commands construct development settings for the explicitly selected zone using local password files. The check command never connects to a database.

[Pydantic settings](../mutex_ai/config.py) define timeout, tool and model ceilings, log level, deployment zone and offline model mode. Development uses the issuer https://operations.localhost or https://lab.localhost and the matching mutex_ai:ZONE:agent audience. MUTEX_AI_CARDS accepts a JSON mapping from role ID to HTTPS card URL and SHA-256 digest. The allowed path is /ROLE/.well-known/agent-card.json on the zone's localhost name. Empty pins deny peer lookup. These are bootstrap settings. A live transport must independently verify fetched card contents, TLS identity, grants and the remaining budget.

The CLI emits JSON events with zone, operation, outcome, trace ID and span ID to stderr. The process-local OpenTelemetry provider has no default exporter. Tests inject an in-memory exporter and verify that exception text is absent. Never log raw arguments, evidence, credentials or untrusted messages.

## Documentation checks

Use one top-level heading on each guide, ATX headings and relative Markdown links. Add every new guide under docs to the [handbook](README.md). Stage new files before running `make docs`. The checker reads tracked paths and working tree contents. In a pre-commit run the hook framework hides unstaged changes. Deleting or renaming a linked non-Markdown file also requires updating its links.

The [offline validator](../scripts/check_docs.py) checks required pages, handbook inclusion, inline link and image destinations, reference definitions, simple heading fragments and fenced code blocks. It compares annotated Settings field names with the runtime table in the [configuration reference](configuration-reference.md). Keep the table format and document test-only variables separately.

Use simple heading text for anchors. This is a repository-specific check, not a full Markdown renderer. Manually review external URLs, HTML, complex anchors, configuration defaults, diagrams and operational claims. Run `uv run --locked python -m unittest tests.docs.test_docs -v` when changing validation.

## Test layout

Place offline runtime tests under `tests/mutex_ai/`, role instruction checks under `tests/agents/`, and SDK interoperability tests under `tests/adk/`. The `docs/`, `scripts/` and `site/` packages inside `tests/` cover their corresponding repository folders. Database suites live in `tests/integration/`, callback benchmarks in `tests/benchmarks/`, and reusable fixtures and worker processes in `tests/support/`. Contract tests stay beside the schemas and run through `make contracts`.

Use `test_*.py` for discoverable suites and add an `__init__.py` when creating a test package. Run a module directly, for example `uv run --locked python -m unittest tests.adk.test_adk_a2a -v`. For full discovery use `make test`, which imports suites relative to the repository root.

## Verification

| Command | Coverage |
| --- | --- |
| `make docs` | Offline handbook, local links, headings and configuration names |
| `make format` | Apply Ruff fixes and formatting |
| `make check` | Lock and compatibility files, Ruff, strict mypy on foundation modules, contract regeneration and unittest discovery |
| `make qa` | Offline development checks, smoke and hooks with structured status; see [QA toolkit](qa-agent-toolkit.md) |
| `make smoke` | Version, configuration and offline A2A exchange |
| `make integration` | All runtime tests, SQL integrity and RLS in both zones, failover and callback benchmark. Fails on skips |
| `make ci` | Locked sync, checks, contracts, smoke, full integration and pre-commit |
| `make package` | Wheel build, clean installation and tests outside the checkout |
| `make audit` | Known vulnerabilities in every locked dependency |
| `make changelog` | Preview of the pending changelog entries |
| `make benchmark` | Explicit policy benchmark |

Database tests create temporary databases and roles. Supply MUTEX_AI_TEST_ADMIN_DSN only for an isolated disposable cluster with the privileges required by the SQL tests. Use neither live databases nor development volumes for this purpose. Without that variable local discovery skips integration checks. The [CI workflow](../.github/workflows/ci.yml) creates a separate disposable cluster on loopback port 55433. It uses a read-only GitHub token and no provider secrets.

Use `uv run --locked python -m mutex_ai.contracts.export` after deliberate contract changes. Review the generated diff. For failed lock checks compare pyproject.toml and the direct requirements files, run `uv lock` and review the resulting pins. For occupied ports stop the conflicting local service or use another development machine. Keep production and lab isolated.
