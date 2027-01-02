# Contributing to mutex-ai

Start with [DEVELOPMENT.md](DEVELOPMENT.md) and the [code of conduct](CODE_OF_CONDUCT.md). Report sensitive issues through [private disclosure](SECURITY.md). Keep examples synthetic.

1. Look for an existing issue and discuss changes to public contracts or trust boundaries before implementation.
2. Fork the repository, branch from main and run `make setup`. Review local hooks before installing them. Use `make dev` for local databases.
3. Add regression tests. Include denial cases for authentication, policy and data-access changes. Keep the roster, grants, seeds and architecture documents consistent.
4. Run `make format`, `make check` and `uv run --locked pre-commit run --all-files`. Use the disposable integration suite for database or runtime changes. State what you could not run.
5. Add a [changelog entry](changelog.d/README.md) as a new file in `changelog.d`. Do not edit CHANGELOG.md.
6. Open a focused pull request with the issue link, rationale, tests, migration impact and rollback plan. Address review before merging.

Read the [handbook](docs/README.md) and [review responsibilities](docs/governance.md). Stage new guides, add them to the handbook and run `make docs`. Flag planned behavior explicitly. Link operational changes to the relevant [release gate](docs/production-readiness.md) and keep unverified results open.

Use `uv add` or `uv lock --upgrade-package NAME` for dependency changes. Keep the compatibility requirements files synchronized with the direct runtime pins. Review lockfile changes and run the ADK/A2A probe. Do not edit generated schemas by hand.

Contributions are submitted under the repository's [Apache License 2.0](LICENSE).

For coding assistants, follow the [agentic coding setup](docs/agentic-coding.md). The shared contribution requirements in AGENTS.md apply regardless of assistant.
