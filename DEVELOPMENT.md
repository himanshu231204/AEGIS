# Developing mutex-ai

This page gets you from a fresh clone to a pull request. The [detailed guide](docs/development.md) explains how each part works, and [CONTRIBUTING.md](CONTRIBUTING.md) lists what a pull request needs.

## Prerequisites

| Tool | Needed for |
| --- | --- |
| Git, GNU Make, OpenSSL | Everything |
| Python 3.12 and [uv](https://docs.astral.sh/uv/) | Everything |
| Docker with Compose v2 | Local databases and the full test suite |

Use Linux, macOS or WSL. You do not need a cloud account or a model API key.

## Set up

```bash
git clone https://github.com/himanshu231204/mutex-ai.git
cd mutex-ai
make setup
make check
```

`make setup` installs the locked dependencies and the Git hooks, then runs an offline test. `make check` should pass before you change anything. It skips the database tests, which need the extra step below.

For ADK development with a coding assistant, run `uvx google-agents-cli setup`. See [Google ADK coding skills](docs/agentic-coding.md#google-adk-coding-skills) for the install scope and preview command.

For Visual Studio Code, see the [VS Code development setup](docs/vscode.md). Shared settings, debugger profiles and tasks use this same locked toolchain.

## Everyday commands

| Command | Use it to |
| --- | --- |
| `make format` | Fix formatting and simple lint errors |
| `make check` | Run lint, type checks, contract checks and offline tests |
| `make dev` | Start, migrate and seed both local databases |
| `make status` | Check that migrations are up to date |
| `make down` | Stop the local databases and keep their data |
| `make docs` | Check documentation links and headings |
| `make changelog` | Preview the notes for the next release |
| `make audit` | Check dependencies for known vulnerabilities |
| `make package` | Build the package and test it in a clean environment |
| `make site` | Preview the website at `http://localhost:4173` |

Run one test file while you work:

```bash
uv run --locked python -m unittest tests.mutex_ai.test_safety -v
```

## Run the full test suite

The database tests create and drop databases and roles. Run them only against a throwaway PostgreSQL server, never against a live database or the ones from `make dev`.

Start one that listens only on your computer:

```bash
docker run --rm -d --name mutex-ai-test -p 127.0.0.1:55433:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17.12
```

Wait up to a minute for it to accept connections:

```bash
for attempt in $(seq 1 30); do docker exec mutex-ai-test pg_isready -h 127.0.0.1 -U postgres && break; sleep 2; done
```

Run the suite. It fails if any test is skipped.

```bash
MUTEX_AI_TEST_ADMIN_DSN="postgresql://postgres@127.0.0.1:55433/postgres" make integration
```

Stop and delete the server:

```bash
docker stop mutex-ai-test
```

## Where things live

| To change | Edit | Also |
| --- | --- | --- |
| Runtime, policy or safety code | `mutex_ai/` | Add a test in `tests/`, including a case that must be refused |
| Tool and API contracts | `mutex_ai/contracts/` | Run `uv run --locked python -m mutex_ai.contracts.export` and review the diff. Never edit `generated/` by hand |
| Agent roles | `docs/agent-registry.json` and `agents/` | Keep the SQL seeds and model profiles in step |
| Database schema | A new numbered file in `db/` | Update the plan in `mutex_ai/migrations.py`. Never edit an existing migration |
| Dependencies | `pyproject.toml` | Keep the `requirements.txt` files in step, then run `uv lock` and `make audit` |
| Documentation | `docs/` | Link new pages from `docs/README.md` and the list in `site/app.js`. Merging to `main` publishes them on the website |
| Website | `site/` | Preview with `make site` |

Record design decisions in the [decision log](docs/decisions.md) and add a [changelog entry](changelog.d/README.md) for every pull request.

## Open a pull request

1. Create a branch from the latest `main`.
2. Make a focused change with tests.
3. Run the checks:

   ```bash
   make format check
   ```

   ```bash
   uv run --locked pre-commit run --all-files
   ```

4. Add a file such as `changelog.d/fix-lease-renewal.fixed.md` that describes the change and ends with your GitHub username, as in `(@your-username)`.
5. Run the full test suite if you changed runtime or database code.
6. Push and open the pull request. Say what you tested and what you could not run.

CI runs the offline checks, database tests, package test and security scans. Merge only when `verify` and the security checks pass. Maintainers publish versions by following the [release process](docs/release-process.md).

## Common problems

| Problem | Fix |
| --- | --- |
| Port 55431, 55432 or 55433 is in use | Stop the program or old container using it, then try again |
| Database login fails after `.mutex-ai` was deleted | Restore the password files. If the local data is disposable, run `docker compose down --volumes`, then `make dev` |
| A setting is ignored | Settings start with `MUTEX_AI_`. Check them with `uv run --locked python -m mutex_ai check` |
| Database tests are skipped | Set `MUTEX_AI_TEST_ADMIN_DSN` as shown above |
| The changelog check fails | Add an entry that ends with the pull request author's username. See [changelog entries](changelog.d/README.md) |
| `make docs` cannot find a new page | Stage it with `git add` first |

See [troubleshooting](docs/troubleshooting.md) for more. Never commit `.env`, `.mutex-ai`, keys or real security data. Report vulnerabilities [privately](SECURITY.md).
