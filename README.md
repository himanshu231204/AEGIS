<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
  <img src="assets/logo.svg" alt="mutex-ai shield emblem" width="128" height="128">
</picture>

# mutex-ai

Deterministic agentic cybersecurity runtime for scoped investigation, remediation review and isolated evaluation.

[![PyPI version](https://img.shields.io/pypi/v/mutex-ai?style=flat-square&logo=pypi&logoColor=white&label=PyPI)](https://pypi.org/project/mutex-ai/)
[![Python version](https://img.shields.io/pypi/pyversions/mutex-ai?style=flat-square&logo=python&logoColor=white&label=Python)](https://pypi.org/project/mutex-ai/)
[![Development status](https://img.shields.io/pypi/status/mutex-ai?style=flat-square&label=status&color=orange)](docs/production-readiness.md)
[![CI](https://img.shields.io/github/actions/workflow/status/himanshu231204/mutex-ai/ci.yml?style=flat-square&branch=main&label=CI)](https://github.com/himanshu231204/mutex-ai/actions/workflows/ci.yml)
[![Security scans](https://img.shields.io/github/actions/workflow/status/himanshu231204/mutex-ai/security.yml?style=flat-square&branch=main&label=security)](https://github.com/himanshu231204/mutex-ai/actions/workflows/security.yml)
[![License: Apache 2.0](https://img.shields.io/pypi/l/mutex-ai?style=flat-square&label=license&color=blue)](LICENSE)
<br>
[![Google ADK 2.17.1](https://img.shields.io/badge/Google%20ADK-2.17.1-4285F4?style=flat-square)](docs/low-level-design.md)
[![A2A 1.0 HTTP+JSON](https://img.shields.io/badge/A2A-1.0-5965A8?style=flat-square)](docs/a2a.md)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?style=flat-square&logo=postgresql&logoColor=white)](docs/database.md)

[Quick start](#quick-start) · [Architecture](#architecture) · [How it integrates](#how-it-integrates) · [Documentation](#documentation) · [Roadmap](#roadmap) · [Contribute](#contributing)

</div>

> [!WARNING]
> **Developer preview (`0.1.0a1`).** Offline and local development only—do not connect to live systems. Full workflows and all production [release gates](docs/production-readiness.md) (`G1–G7`) are open.

```bash
pip install mutex-ai==0.1.0a1
```

## Architecture

17 roles across four coordinator graphs (**8 workflow · 9 LLM**), powered by **Google ADK 2.17.1**, **6 mandatory plugins**, authenticated **A2A 1.0 HTTP+JSON**, and **25 typed MCP tools** over isolated PostgreSQL 17 zones.

```mermaid
flowchart TD
    E[Authorized telemetry] --> C[C0 Commander]
    C -->|A2A| B[B0 Blue triage]
    C -->|A2A| P[P0 Purple coordinator]
    B --> BA[B1–B5 Analysts]
    P --> PR[P1–P5 Review & verify]
    BA --> G[Policy & typed MCP tools]
    PR --> G
    G --> O[(Operations PostgreSQL · :55431)]
    LB[Synthetic fixtures] --> R[R0 Lab coordinator]
    R --> RA[R1–R3 Lab agents]
    RA --> L[(Isolated Lab PostgreSQL · :55432)]
```

| Layer | Implemented (`0.1.0a1`) | Planned |
| --- | --- | --- |
| Runtime | Guarded ADK factory, 6 mandatory plugins, offline probe | Full role builders & coordinator workflows (`M01–M08`) |
| Controls | PostgreSQL policy, budgets, leases, audit, fenced effects | Native ADK session persistence, live A2A transport |
| Contracts | Signed read-only connector, Pydantic/MCP/FastAPI schemas | Additional qualified connectors, LiteLLM routing |
| Evaluation | Synthetic lab schema, RLS/integrity tests, CI | ADK Eval, Langfuse & Jev shadow pilot (`M09`) |

See [high-level design](docs/high-level-design.md), [low-level design](docs/low-level-design.md), [agent registry](docs/agent-registry.json) and [graph workflows](docs/graph-workflows.md).

## How it integrates

1. **Enroll** — Register authorized assets, tenant boundaries and read-only source scopes via the [integration guide](docs/integration-guide.md).
2. **Ingest** — Pull signed, redacted observations through the [read-only connector manager](docs/connector-manager.md)—no raw provider secrets reach models.
3. **Investigate & review** — Correlate evidence into versioned cases across Blue and Purple lanes behind independent policy and budget checks.
4. **Verify & deliver** — Require fenced receipts and human approval before any change; proposed external APIs are specified in the [Integration Platform HLD](docs/integration-platform-hld.md).

## Quick start

Requires Git, Python 3.12, `uv`, GNU Make, OpenSSL and Docker Compose v2 (for databases). No cloud account or model key is needed.

```bash
git clone https://github.com/himanshu231204/mutex-ai.git
cd mutex-ai
make setup && make dev
```

| Command | Purpose |
| --- | --- |
| `make setup` | Install locked deps, Git hooks and run offline ADK/A2A probe |
| `make dev` / `make down` | Start/stop isolated Operations (`:55431`) and Lab (`:55432`) PostgreSQL |
| `make check` | Lint, strict mypy, contract regeneration and unit tests |
| `make smoke` | Verify config and offline A2A compatibility |
| `make docs` | Validate Markdown links, headings and config names |
| `make site` | Preview the project website on port `4173` |
| `make integration` | Full DB suite (disposable cluster via `MUTEX_AI_TEST_ADMIN_DSN` only) |

See [DEVELOPMENT.md](DEVELOPMENT.md) and [docs/development.md](docs/development.md) for details.

## Documentation

| Area | Links |
| --- | --- |
| Design | [Handbook](docs/README.md) · [Architecture](docs/architecture.md) · [Teams](docs/teams.md) · [Decisions](docs/decisions.md) |
| State & API | [Database](docs/database.md) · [A2A](docs/a2a.md) · [API/MCP](docs/api.md) · [Case service](docs/case-service.md) |
| Safety & Ops | [Agent safety](docs/agent-safety.md) · [Policy](docs/policy.md) · [Threat model](docs/threat-model.md) · [Release gates](docs/production-readiness.md) |
| Engineering | [Configuration](docs/configuration-reference.md) · [Testing](docs/testing-strategy.md) · [Releasing](RELEASE.md) · [Changelog](CHANGELOG.md) |

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| Phase 0 / 0.5 | Repository engineering, docs and standards | Complete |
| `M01–M05` | ADK, PostgreSQL sessions, A2A, model routing, first case | Planned |
| `M06–M08` | Blue, Purple and isolated Red Team workflows | Planned |
| `M09–M10` | Decision evaluation, reliability and release qualification | Planned |

Track progress in the [roadmap](docs/roadmap.md), [contributor backlog](docs/contributor-backlog.md) and [milestones](https://github.com/himanshu231204/mutex-ai/milestones).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), or pick a [good first issue](https://github.com/himanshu231204/mutex-ai/issues?q=is%3Aissue+is%3Aopen+label%3A%22good%20first%20issue%22). Report vulnerabilities via [SECURITY.md](SECURITY.md). Licensed under [Apache 2.0](LICENSE).
