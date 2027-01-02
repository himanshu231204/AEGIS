# AEGIS engineering handbook

Start with [local development](development.md) and the [contributor backlog](contributor-backlog.md). For deployment decisions use the [release gates](production-readiness.md). Designs describe intended behavior. The [changelog](../CHANGELOG.md) records delivered features.

## Contributing and planning

- [AEGIS development guide](development.md)
- [Project governance](governance.md)
- [Glossary](glossary.md)
- [Implementation roadmap](roadmap.md)
- [Contributor backlog](contributor-backlog.md)
- [Architecture decision log](decisions.md)

## Architecture and agents

- [Architecture](architecture.md)
- [AEGIS high-level design](high-level-design.md)
- [AEGIS low-level design · ADK and A2A](low-level-design.md)
- [Red, Blue and Purple teams](teams.md)
- [Defining an ADK agent in AEGIS](agent-definition.md)
- [ADK package layout](agent-layout.md)
- [Dynamic delegation with Google ADK graphs](graph-workflows.md)
- [AEGIS A2A communication contract](a2a.md)
- [From a security finding to a verified fix](tools.md)
- [Agent API and MCP contracts · v1](api.md)

## Data and execution

- [PostgreSQL persistence design](database.md)
- [AEGIS entity relationships](erd.md)
- [Case service](case-service.md)
- [Context and memory in AEGIS](context-memory.md)
- [Read-only connector manager](connector-manager.md)
- [Model routing with LiteLLM](model-routing.md)
- [Central authorization for AEGIS](policy.md)
- [Distributed execution supervisor](supervisor.md)
- [Distributed cancellation and effect publication](distributed-execution.md)
- [Agent control and layered guardrails](agent-safety.md)

## Quality and release

- [Production readiness](production-readiness.md)
- [Testing strategy](testing-strategy.md)
- [Decision quality and continuous improvement](decision-harness.md)
- [PostgreSQL callback cost](callback-benchmark.md)
- [Dependency and build integrity](dependency-security.md)
- [Release process](release-process.md)

## Operations and security

- [Integrating AEGIS with your infrastructure](integration-guide.md)
- [Configuration reference](configuration-reference.md)
- [Deployment guide](deployment.md)
- [Threat model](threat-model.md)
- [Credential lifecycle](secrets-management.md)
- [Data governance](data-governance.md)
- [Observability](observability.md)
- [Service objectives and agreements](slo-sla.md)
- [AEGIS incident response](incident-response.md)
- [Response and remediation](operations.md)
- [Disaster recovery](disaster-recovery.md)
- [Troubleshooting](troubleshooting.md)
