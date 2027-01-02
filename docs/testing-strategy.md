# Testing strategy

Use synthetic cases, local doubles and disposable databases. Record commit, platform, commands, results, exclusions and reviewer. A skipped required scenario leaves the gate open.

| Layer | Command or exercise | Required evidence |
| --- | --- | --- |
| Documentation | `make docs` | Required pages, local links, headings, handbook coverage and configuration keys agree |
| Static and contract | `make check` | Lock, scoped type checks, Ruff, generated schema diff, contract tests and discovery |
| Offline QA evidence | `make qa` | Structured command results for check, smoke and hooks; no integration or release qualification |
| SDK | `make smoke` | Pinned Google ADK and A2A HTTP+JSON exchange without provider access |
| Repository hooks | `uv run --locked pre-commit run --all-files` | All applicable hooks pass |
| Database | `make integration` | Disposable PostgreSQL only, both zones, RLS, migrations, cancellation and benchmark with no skipped tests |
| Continuous integration | `make ci` | Locked sync, checks, smoke, integration and hooks. The [workflow](../.github/workflows/ci.yml) runs the same targets and the package test in parallel jobs. `verify` passes only when all of them pass |
| Recovery | [Two-host exercise](distributed-execution.md) and [restore drills](disaster-recovery.md) | Distinct failure domains, fencing, committed receipts and measured recovery |
| Scenario | [Evaluation harness](decision-harness.md) | Reviewed labels, exact required calls, grounded results, abstentions and policy outcomes |

## Environment and scope

Run from a clean checkout after [setup](development.md). Local discovery can skip database tests. Only supply MUTEX_AI_TEST_ADMIN_DSN for a disposable cluster. A host-loss test without MUTEX_AI_FAILOVER_SSH uses a subprocess. The callback benchmark measures policy overhead, not end-to-end latency.

For new behavior cover success, denied scope, malformed input, repeated delivery and interrupted execution where relevant. For a new agent include zone, tools, session keys, model profile and A2A edge checks. For a migration cover fresh setup, repeat application and checksum mismatch. Add a failing regression case before correcting a defect.

Inspect failures before retrying. Retain the failed run and identify fixes. Never hide flakiness by removing assertions or counting skips as qualification. Link release evidence to [the relevant gate](production-readiness.md#release-gates).

## Coding-agent QA

Use the [QA Agent Toolkit](qa-agent-toolkit.md) with Codex, Antigravity or Claude Code to plan and execute appropriate tests using the existing locked stack. Its offline report records command results and exclusions; a green report does not establish complete test coverage or close G1–G7.
