# Changelog

Notable changes to mutex-ai. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). There is no supported production release yet.

Changes for the next release are listed in [changelog.d](changelog.d/README.md). Run `make changelog` to preview them. Do not add entries to this file.

<!-- towncrier release notes start -->

## [0.1.0a1] - 2027-01-02

### Breaking

- Moved the `contracts` package to `mutex_ai.contracts`. Update your imports. (@himanshu231204)
- Renamed the local Compose project to `mutex-ai-dev`, its databases to `mutex_ai_operations` and `mutex_ai_lab`, and their owner to `mutex_ai_owner`. Update any `AEGIS_DATABASE_DSN`. Stop the old `aegis-dev` containers before running `make dev`. Local databases start empty. (@himanshu231204)
- Renamed the project from AEGIS to mutex-ai and the Python package from `aegis_runtime` to `mutex_ai`. This breaks imports and `python -m` commands. (@himanshu231204)
- Removed the old name from settings, database schemas, contract IDs and token audiences. Rename `AEGIS_` settings to `MUTEX_AI_` in `.env`. The password folder is now `.mutex-ai`. Recreate any database from before this change, because it cannot be upgraded. See [D36](https://github.com/himanshu231204/mutex-ai/blob/main/docs/decisions.md). (@himanshu231204)
- Read tools return typed observations. Servers must return the new `observations` field. (@himanshu231204)

### Added

- Added an experimental case service. It opens cases from sign-in events, creates revisions, admits C0 and supports review, closure and reopening. Operations databases need migration 006. (@himanshu231204)
- Added configuration checks, structured CLI logs with OpenTelemetry IDs, CI and contribution templates. (@himanshu231204)
- Added DEVELOPMENT.md, a quick guide from clone to pull request. (@himanshu231204)
- Added the experimental guarded agent factory, authorization, execution supervisor, remote cancellation and signed sign-in connector. (@himanshu231204)
- Prepared the first pre-alpha release with scoped developer-preview installation instructions and package verification. Production deployment remains unqualified. (@himanshu231204)
- Added an installable package, `make package` and a tag-triggered PyPI release workflow. (@himanshu231204)
- Added a locked Python 3.12 workspace, offline ADK and A2A interoperability probe, isolated development databases and a migration ledger. (@himanshu231204)
- Added the project website, its GitHub Pages workflow and a new logo. (@himanshu231204)
- Added the [Phase 0.5 handbook](https://github.com/himanshu231204/mutex-ai/blob/main/docs/README.md), production qualification gates and offline documentation checks in Make, pre-commit and CI. (@himanshu231204)

### Changed

- Changelog entries are now separate files in `changelog.d/`, merged into `CHANGELOG.md` at release. CI requires one in every pull request. (@himanshu231204)
- The supervisor reserves slots for delegated work, and the default run budget covers all three attempts. (@himanshu231204)
- Denied model tool calls no longer end a run until the third denial. Lost authority still ends it immediately. (@himanshu231204)
- Upgraded FastAPI to 0.170.4, Pydantic to 2.14.4, HTTPX to 0.29.0 and the MCP SDK to 2.4.1. The generated contracts are unchanged, but Python code that reads MCP results must use `is_error` and `structured_content`. (@himanshu231204)
- Split CI into parallel jobs, added CodeQL and a dependency audit, and made releases run the full CI and create a GitHub Release. (@himanshu231204)
- Started work finishes on its pinned revision. Superseded work cannot publish. (@himanshu231204)

### Fixed

- A failed policy check during a tool call now ends the run, and a tool can no longer imitate a denial to skip result validation. (@himanshu231204)
- Fixed the policy service refusing every model request that offered a tool with a reference parameter. (@himanshu231204)

### Security

- Upgraded mcp and PyJWT to releases that fix 20 known vulnerabilities. (@himanshu231204)

---
