# Changelog

## Unreleased

- Renamed the project from AEGIS to mutex-ai and the Python package from `aegis_runtime` to `mutex_ai`. This breaks imports and `python -m` commands.
- Renamed the local Compose project to `mutex-ai-dev`, its databases to `mutex_ai_operations` and `mutex_ai_lab`, and their owner to `mutex_ai_owner`. Update any `AEGIS_DATABASE_DSN`. Stop the old `aegis-dev` containers before running `make dev`. Local databases start empty.
- Breaking: removed the old name from settings, database schemas, contract IDs and token audiences. Rename `AEGIS_` settings to `MUTEX_AI_` in `.env`. The password folder is now `.mutex-ai`. Recreate any database from before this change, because it cannot be upgraded. See [D36](docs/decisions.md).
- Moved the `contracts` package to `mutex_ai.contracts`. This is a breaking import change.
- Upgraded mcp and PyJWT to releases that fix 20 known vulnerabilities.
- Added DEVELOPMENT.md, a quick guide from clone to pull request.
- Added the project website, its GitHub Pages workflow and a new logo.
- Split CI into parallel jobs, added CodeQL and a dependency audit, and made releases run the full CI and create a GitHub Release.
- Added an installable package, `make package` and a tag-triggered PyPI release workflow. Nothing has been published.
- Added the [Phase 0.5 handbook](docs/README.md), production qualification gates and offline documentation checks in Make, pre-commit and CI.

- Added a locked Python 3.12 workspace, offline ADK and A2A interoperability probe, isolated development databases and a migration ledger.
- Added configuration checks, structured CLI logs with OpenTelemetry IDs, CI and contribution templates.
- Existing experimental features include the guarded agent factory, authorization, execution supervisor, remote cancellation and signed sign-in connector.
- Read tools return typed observations. This is a breaking change to the MCP result contract.
- Denied model tool calls no longer end a run until the third denial. Lost authority still ends it immediately.
- Fixed the policy service refusing every model request that offered a tool with a reference parameter.
- The supervisor reserves slots for delegated work, and the default run budget covers all three attempts.
- Started work finishes on its pinned revision. Superseded work cannot publish.
- Added an experimental case service. It opens cases from sign-in events, creates revisions, admits C0 and supports review, closure and reopening. Operations databases need migration 006.
- A failed policy check during a tool call now ends the run, and a tool can no longer imitate a denial to skip result validation.

There is no supported production release yet.
