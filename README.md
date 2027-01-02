# AEGIS

**Autonomous Enterprise Guardian and Intelligence System**

AEGIS is a proposed cybersecurity platform built around Google ADK. It will help security teams answer three questions about infrastructure they operate.

- Which systems have current security coverage?
- When an alert fires, what happened and what can we safely contain?
- After a patch, what evidence shows the problem is resolved?

**Phase 0 development foundation available.** The repository includes [six mandatory ADK plugins](docs/agent-safety.md) and offline ADK, FastAPI and MCP tests. Live agents and provider integrations are pending.

**Phase 0.5 engineering standards available.** Use the [engineering handbook](docs/README.md) for the configuration reference, operating procedures and review requirements. [Production deployment remains blocked](docs/production-readiness.md). Run `make docs` to check the documentation offline.

## Run locally

From a trusted checkout with Git, Make and uv, run `make setup`. It installs the locked Python 3.12 environment and Git hooks, then runs an offline Google ADK workflow through A2A HTTP+JSON. No cloud key is needed. Use `make dev` to also start and migrate separate operations and lab databases with Docker Compose.

[Developer setup](docs/development.md) · [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)

## Development standard

Build all 17 roles with Google ADK for Python (above 2.0). Use native ADK agents, workflows, runners, tools, callbacks, sessions and evaluation first. Keep LiteLLM for model routing and A2A for agent communication. See the [runtime design](docs/low-level-design.md).

## Start here

| Document | What it covers |
| --- | --- |
| [Red, Blue and Purple teams](docs/teams.md) | Team responsibilities, permissions and a worked incident handoff |
| [Connector manager](docs/connector-manager.md) | Signed, read-only sign-in exports, asset coverage and B1 evidence references |
| [Callback benchmark](docs/callback-benchmark.md) | PostgreSQL authorization and audit latency against the 60-second investigation deadline |
| [PostgreSQL schema](docs/database.md) | [Entity diagrams](docs/erd.md), [migrations and tests](db/) for operations and the isolated lab |
| [Agent APIs and MCP tools](docs/api.md) | [Python contracts](contracts/), [OpenAPI and MCP schemas](contracts/generated/) and offline tests |
| [LiteLLM model routing](docs/model-routing.md) | Provider-independent ADK profiles, deployment selection and fallback rules |
| [Context and memory](docs/context-memory.md) | Per-task state, model context limits and reviewed knowledge |
| [ADK Graph Workflows](docs/graph-workflows.md) | Four coordinator graphs, 13 specialists and dynamic A2A delegation |
| [ADK package layout](docs/agent-layout.md) | Factory design and versioned instructions for all 17 roles |
| [Authorization and budgets](docs/policy.md) | PostgreSQL policy decisions, task grants, audit and emergency controls |
| [Distributed execution](docs/distributed-execution.md) | Remote A2A cancellation, MCP lease checks, atomic effects and two-host test instructions |
| [Execution supervisor](docs/supervisor.md) | PostgreSQL scheduling, leases, cancellation, recovery and duplicate prevention for all 17 roles |
| [Agent safety](docs/agent-safety.md) | ADK plugins, worker limits, independent enforcement and emergency stops |
| [Low-level design](docs/low-level-design.md) | 17 Google ADK roles, permissions, memory and [agent registry](docs/agent-registry.json) |
| [A2A contract](docs/a2a.md) | Agent Cards, task routing, message examples and failure handling |
| [High-level design](docs/high-level-design.md) | System boundaries, deployment, workflows, data ownership and recovery |
| [Decision log](docs/decisions.md) | Design rationale and choices still open |
| [Tools and patch verification](docs/tools.md) | Who diagnoses an issue, who changes the system and what proves the fix |
| [Architecture](docs/architecture.md) | Data sources, ADK roles, trust boundaries and integration choices |
| [Response and remediation](docs/operations.md) | A live login incident, patch verification, approvals and rollback |
| [Implementation roadmap](docs/roadmap.md) | First working deployment, evaluation criteria and open decisions |
| [Security policy](SECURITY.md) | Responsible use and private reporting |

## How it fits together

```mermaid
flowchart TD
    A[Managed infrastructure] --> B[Security controls and sensors]
    B --> C[Immediate protection]
    B --> D[Events and findings]
    D --> E[ADK investigation]
    E --> F[Policy check]
    F -->|Denied| G[Record and escalate]
    F -->|Approval required| H[Human review]
    H -->|Approved| I[Scoped executor]
    F -->|Preauthorized| I
    I --> J[Verify outcome]
    J -->|Unhealthy| K[Rollback and notify]
    J -->|Healthy| L[Record evidence]
```

The first milestone is a read-only deployment with one real telemetry source. An operator should be able to trace a finding back to its evidence and see when a source stops reporting. A quiet dashboard alone cannot establish that a system is secure.

## Scope

Target environments include Linux and Windows hosts, web applications and APIs, AWS, Azure, Google Cloud, containers, Kubernetes and enterprise identity systems. Support will depend on the connectors deployed and the permissions granted.

AEGIS focuses on defense within authorized environments. Automated exploitation, retaliation against external systems and unrestricted shell access are outside this design.

## License

[Apache License 2.0](LICENSE). Third-party integrations retain their own licenses and service terms.
