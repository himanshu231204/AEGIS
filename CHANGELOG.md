# Changelog

## Unreleased

- Added the [Phase 0.5 handbook](docs/README.md), production qualification gates and offline documentation checks in Make, pre-commit and CI.

- Added a locked Python 3.12 workspace, offline ADK and A2A interoperability probe, isolated development databases and a migration ledger.
- Added configuration checks, structured CLI logs with OpenTelemetry IDs, CI and contribution templates.
- Existing experimental features include the guarded agent factory, authorization, execution supervisor, remote cancellation and signed sign-in connector.
- Read tools return typed observations. This is a breaking change to the MCP result contract.
- Denied model tool calls no longer end a run until the third denial. Lost authority still ends it immediately.
- Fixed the policy service refusing every model request that offered a tool with a reference parameter.
- The supervisor reserves slots for delegated work, and the default run budget covers all three attempts.
- Started work finishes on its pinned revision. Superseded work cannot publish.
- Added the proposed case service design. It is not implemented.

There is no supported production release yet.
