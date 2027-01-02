<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
  <img src="assets/logo.svg" alt="mutex-ai shield emblem" width="144" height="144">
</picture>

# mutex-ai

Open-source, agentic cybersecurity for evidence-driven investigation, remediation review and continuous security evaluation.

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

[Quick start](#quick-start) · [Integration guide](docs/integration-guide.md) · [Architecture](#architecture) · [Documentation](#documentation) · [Roadmap](#roadmap) · [Contribute](#contributing)

</div>

> [!WARNING]
> **Developer preview. Do not connect it to live systems or use it in production.** Version `0.1.0a1` supports offline and local development only, and anything can change in the next release. Full agent workflows, live integrations and all production [release gates](docs/production-readiness.md) are still open.

Install the preview from [PyPI](https://pypi.org/project/mutex-ai/) in a separate Python 3.12 environment. See the [release notes](https://github.com/himanshu231204/mutex-ai/releases/tag/v0.1.0a1) and [roadmap](#roadmap).

```bash
pip install mutex-ai==0.1.0a1
```

## What is mutex-ai?

mutex-ai brings coordinated AI agents and deterministic security controls into a single architecture. It is designed to help teams understand their security coverage, investigate alerts, prepare evidence-backed remediation and independently verify outcomes.

| Capability | Intended outcome |
| --- | --- |
| Continuous coverage | Track authorized assets, source health and evidence freshness |
| Agentic investigation | Correlate identity, workload, network and cloud observations using scoped access |
| Remediation review | Propose reversible changes with evidence, approval and independent verification |
| Isolated evaluation | Replay reviewed synthetic fixtures and assess policy compliance and task quality |

Work on authorized environments only. Automated exploitation of live systems, retaliation against external systems and unrestricted shell access are outside this design.

## Architecture

mutex-ai uses Google ADK for every role, authenticated A2A for peer communication, and typed MCP tools behind independent authorization. The planned fleet has **17 agents** across four coordinator graphs.

| Group | Roles | Responsibility |
| --- | ---: | --- |
| Command | C0 | Route cases, maintain scope and preserve escalation |
| Blue Team | B0–B5 | Investigate, correlate evidence and propose bounded responses |
| Purple Team | P0–P5 | Review applicability, remediation, verification and regression coverage |
| Red Team | R0–R3 | Evaluate reviewed synthetic scenarios inside a separate lab |

```mermaid
flowchart TD
    E[Authorized telemetry] --> C[C0 Commander]
    C -->|A2A| B[Blue coordinator]
    C -->|A2A| P[Purple coordinator]
    B --> BA[Scoped analysts]
    P --> PR[Review and verification]
    BA --> G[Policy and typed MCP tools]
    PR --> G
    G --> O[(Operations PostgreSQL)]
    LB[Reviewed synthetic fixtures] --> R[Red coordinator]
    R --> RA[Lab evaluation agents]
    RA --> L[(Isolated lab PostgreSQL)]
```

Read the [high-level design](docs/high-level-design.md), [low-level design](docs/low-level-design.md), [role registry](docs/agent-registry.json) and [graph workflow design](docs/graph-workflows.md) for permitted edges and boundaries.

### Engineering stack

| Layer | Technology |
| --- | --- |
| Agent runtime | Google ADK 2.17.1, native workflows, Runner and plugins |
| Peer protocol | A2A 1.0 HTTP+JSON, Python SDK 1.4.1 |
| API and tools | FastAPI, Pydantic, MCP |
| State and audit | PostgreSQL, zone isolation and scoped grants |
| Model routing | LiteLLM via ADK adapter (planned) |
| Evaluation | Google ADK Eval, self-hosted Langfuse and optional Jev shadow pilot (planned) |
| Engineering | Python 3.12, uv, Ruff, mypy, pre-commit, GitHub Actions |

### Current implementation

| Available in the engineering foundation | Planned and tracked |
| --- | --- |
| Guarded ADK App factory and six mandatory plugins | Complete role-specific builders and coordinator workflows |
| PostgreSQL policy, budgets, audit, scheduling, leases and cancellation | Native session persistence and authenticated peer transport |
| Signed read-only sign-in connector and typed contracts | Additional qualified telemetry sources and live integrations |
| Fenced transactional effects, offline protocol probe and CI | Model routing, full team workflows and release qualification |

## Quick start

**Prerequisites:** Git, Python 3.12, uv, GNU Make and OpenSSL. Docker Compose v2 is required for local database services.

```bash
git clone https://github.com/himanshu231204/mutex-ai.git
cd mutex-ai
make setup
```

The setup installs locked dependencies, prepares Git hooks and runs the offline ADK/A2A interoperability test. No cloud account or model API key is needed.

To start the two local PostgreSQL services and apply the schema:

```bash
make dev
make status
```

Use `make down` to stop services while preserving local volumes.

| Command | Purpose |
| --- | --- |
| `make smoke` | Verify configuration and ADK/A2A compatibility |
| `make docs` | Validate local documentation links, headings and configuration names |
| `make package` | Build the wheel and test it in a clean environment |
| `make site` | Preview the project website on port 4173 |
| `make changelog` | Preview the notes for the next release |
| `make audit` | Check locked dependencies for known vulnerabilities |
| `make check` | Run lint, type checks, contracts and tests |
| `make qa` | Run offline QA checks and emit a structured [evidence report](docs/qa-agent-toolkit.md) |
| `make integration` | Full integration suite with a separately provisioned disposable PostgreSQL cluster |

Start with [DEVELOPMENT.md](DEVELOPMENT.md) to work on the code. See the [detailed developer guide](docs/development.md), [configuration reference](docs/configuration-reference.md) and [testing strategy](docs/testing-strategy.md) for details. Never point integration tests at a live database.

## Repository layout

```text
mutex-ai/
├── mutex_ai/        # Runtime, authorization, supervision, safety and typed contracts
├── agents/          # Versioned role instructions by zone
├── assets/          # Project identity
├── db/              # PostgreSQL migrations, seeds and isolation tests
├── docs/            # Architecture, engineering and operations handbook
├── scripts/         # Verification tooling
├── site/            # Project website
├── tests/           # Regression and integration tests
└── .github/         # CI and contribution templates
```

## Documentation

The [engineering handbook](docs/README.md) indexes all design, implementation and operational documents. For the proposed customer-facing interfaces, see the [Integration Platform HLD](docs/integration-platform-hld.md) and [LLD](docs/integration-platform-lld.md).

| Topic | Start here |
| --- | --- |
| System design | [Architecture](docs/architecture.md) · [Agent teams](docs/teams.md) · [Graph workflows](docs/graph-workflows.md) |
| State and communication | [Database](docs/database.md) · [ERD](docs/erd.md) · [Context and memory](docs/context-memory.md) · [A2A](docs/a2a.md) · [API/MCP](docs/api.md) |
| Runtime controls | [Agent safety](docs/agent-safety.md) · [Policy](docs/policy.md) · [Supervisor](docs/supervisor.md) · [Distributed execution](docs/distributed-execution.md) |
| Intelligence and evaluation | [Model routing](docs/model-routing.md) · [Decision harness](docs/decision-harness.md) · [Callback benchmark](docs/callback-benchmark.md) |
| Security and operations | [Integration guide](docs/integration-guide.md) · [Threat model](docs/threat-model.md) · [Deployment](docs/deployment.md) · [Incident response](docs/incident-response.md) · [Recovery](docs/disaster-recovery.md) |
| Engineering | [Development](docs/development.md) · [Governance](docs/governance.md) · [Release gates](docs/production-readiness.md) · [Releasing](RELEASE.md) · [Changelog](CHANGELOG.md) |

## Roadmap

| Phase | Deliverable | Status |
| --- | --- | --- |
| Phase 0 | Repository engineering | Complete |
| Phase 0.5 | Documentation and engineering standards | Complete |
| M01–M05 | ADK, PostgreSQL sessions, A2A, model routing and first investigation | Planned |
| M06–M08 | Blue, Purple and isolated Red Team workflows | Planned |
| M09 | Decision quality and evaluation | Planned |
| M10 | Reliability and release qualification | Planned |
| M11 | Integration platform | Planned |

Follow the [roadmap](docs/roadmap.md), [contributor backlog](docs/contributor-backlog.md), [GitHub milestones](https://github.com/himanshu231204/mutex-ai/milestones) and [master tracking issue](https://github.com/himanshu231204/mutex-ai/issues/1) for current progress.

## Contributing

Contributions are welcome across agent engineering, backend systems, security controls, testing and documentation. Use the [agentic coding guide](docs/agentic-coding.md) to work with Codex, Google Antigravity or Claude Code, and the [VS Code setup](docs/vscode.md) for debugging and development tasks.

1. Browse the [good first issues](https://github.com/himanshu231204/mutex-ai/issues?q=is%3Aissue+is%3Aopen+label%3A%22good%20first%20issue%22) or select a task from the backlog.
2. Comment on the issue to coordinate work. Follow [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).
3. Include regression tests and documentation, then open a focused pull request linked to the issue.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). For sensitive security reports, use [SECURITY.md](SECURITY.md) and avoid publishing credentials, private logs or incident evidence.

## License

mutex-ai is licensed under the [Apache License 2.0](LICENSE). Third-party integrations retain their respective licenses and service terms.

The [mutex-ai logo](assets/logo.svg) is included in the repository for project materials.
