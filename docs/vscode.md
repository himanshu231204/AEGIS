# Visual Studio Code development setup

The shared `.vscode/` configuration is optional for contributors. It follows [AGENTS.md](../AGENTS.md), the [development guide](development.md), Python 3.12, the locked uv environment, and the existing Make targets. It works on Linux, macOS and WSL; native Windows is outside the supported development toolchain.

## First use

1. Open the repository root as a folder in VS Code. Use a trusted checkout; do not trust unfamiliar repositories just to run their tasks.
2. Install the recommended extensions from the Extensions view. Python, Pylance, Python Debugger and Ruff are the core requirements. Container Tools, YAML, PostgreSQL, GitHub Pull Requests, GitLens and EditorConfig are useful additions. GitHub Copilot and Copilot Chat are optional and may require an account. Review their data-sharing settings and never send secrets or real security evidence to coding assistants.
3. From the Command Palette, select **Tasks: Run Task**, then **Setup · locked dependencies and hooks**. This runs `make setup`. Alternatively execute the same command in a terminal. If the interpreter is not selected, use **Python: Select Interpreter** and select `.venv/bin/python` inside the checkout.
4. Run **Check · all offline checks** to verify the environment.

The Python extension uses the workspace virtual environment and unittest discovery in `tests/`. Ruff prefers the installed locked executable and uses the repository's `pyproject.toml`; it can fall back to its bundled version if needed. Format-on-save and safe Ruff fixes/organize-imports are enabled for Python only. CLI/CI checks remain authoritative. Editor search and watcher exclusions reduce noise and accidental discovery of common local secret paths; they are not an access-control mechanism.

## Run and debug

Open the Run and Debug view, choose a profile and press F5. Set breakpoints normally. The profiles use the selected Python interpreter and the workspace root.

| Profile | What it runs |
| --- | --- |
| mutex-ai: offline configuration check | `python -m mutex_ai check` |
| ADK + A2A: offline SDK probe | The offline SDK adapter test, using an in-process transport fixture |
| ADK: guarded agent workflow tests | The safety and guarded-runner tests with synthetic models and fixtures |
| FastAPI: in-process gateway contracts | The contract suite using the existing FastAPI app factory and test client |
| Python: offline unit test suite | unittest discovery for `test_*.py` |
| Python: Debug Test Explorer selection | The test selected in the Testing view |

These are developer/debugger profiles for currently implemented components. The production service wiring and loadable ADK role packages are still tracked as development work. There is no standalone FastAPI/ADK web launch or listener in this configuration; launching a stub with uvicorn or adk web would not exercise the real authorization boundary. See [ADK package layout](agent-layout.md) and [production readiness](production-readiness.md).

The Testing view lists unittest tests and supports running or debugging individual tests. The committed `.vscode/offline.env` contains non-secret offline defaults; the provided tasks and launch profiles also set the test DSN to an empty value. Integrated terminals on supported platforms default to offline settings. Verify your effective environment and use the explicit offline tasks if in doubt. Do not put credentials in this file or override it with a production DSN. Database-dependent tests will be skipped in offline mode.

## Tasks

Run tasks from the Command Palette with **Tasks: Run Task**. The default build task is **Check · all offline checks** (Ctrl+Shift+B on Linux/Windows; Cmd+Shift+B on macOS). The default test task runs `make test`. No tasks run on folder open.

| Category | Available tasks |
| --- | --- |
| Setup | Setup, Sync |
| Quality | Check, Test, Smoke, Lint, Format, Typecheck, Pre-commit |
| Contracts and documentation | Contracts, Docs, Agent config, IDE config, Changelog |
| Release preparation | Package (build and verify only) |
| Local PostgreSQL | Start local services, Migrate local zones, Seed synthetic data, Migration status, Stop local services |

Tasks call the same Makefile commands or locked pre-commit command used by CI. Format and contract regeneration can modify tracked files, and setup installs local hooks; review the resulting diff.

## Local PostgreSQL development

Check that the Docker context refers to your own local development engine before running container tasks. Use these tasks in order: **Start local services**, **Migrate local zones**, **Seed synthetic data**, **Migration status**. The existing compose configuration binds both databases to loopback only and creates separate local credentials under `.mutex-ai/`.

| Connection | Operations | Lab |
| --- | --- | --- |
| Host | 127.0.0.1 | 127.0.0.1 |
| Port | 55431 | 55432 |
| Database | mutex_ai_operations | mutex_ai_lab |
| Local development user | mutex_ai_owner | mutex_ai_owner |
| Password file | .mutex-ai/operations.password | .mutex-ai/lab.password |

If using the PostgreSQL extension, configure each local connection manually and keep passwords in its secure storage; do not store connection profiles or credentials in shared JSON. These owner connections are for local development only. Use synthetic data and retain zone isolation. **Stop local services** runs `make down` and preserves data volumes.

Full database integration tests create/drop test databases and roles. They must use a separate disposable PostgreSQL server, never the two development services or an operational server. Follow [the disposable PostgreSQL procedure](../DEVELOPMENT.md#run-the-full-test-suite) in a terminal. The shared tasks do not set an active admin DSN or automate destructive tests. CI runs the full database suite separately.

## Maintaining shared settings

Only `settings.json`, `extensions.json`, `launch.json`, `tasks.json` and the non-secret `offline.env` are versioned in `.vscode/`. Keep personal settings in VS Code user settings or local profiles, and do not commit private connection files, credentials, or machine-specific paths. The Git ignore rules and pre-commit hooks reject other tracked IDE paths. These guardrails do not prevent secrets added manually to allowed files; review diffs and never store secrets in them.

After changing shared settings, update the supported inventory and tests in `scripts/check_ide_config.py` and `tests/scripts/test_ide_config.py` if needed, stage the intended files and run:

```bash
make ide-config
make check
uv run --locked pre-commit run --all-files
```

The validator checks the tracked IDE files, strict JSON, manual task targets, offline debugging/DSN defaults and recommended extensions. It is included in lint and pre-commit. It validates the checked-in configuration, not the effective extension settings or the graphical client. Review the live editor settings and use the command-line checks if an extension differs.

References: [VS Code Python testing](https://code.visualstudio.com/docs/python/testing), [Python debugging](https://code.visualstudio.com/docs/python/debugging), [VS Code tasks](https://code.visualstudio.com/docs/debugtest/tasks), and [Ruff editor settings](https://docs.astral.sh/ruff/editors/settings/).
