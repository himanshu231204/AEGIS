# mutex-ai engineering handbook

Start with [local development](development.md) and the [contributor backlog](contributor-backlog.md). For deployment decisions use the [release gates](production-readiness.md). Designs describe intended behavior. The [changelog](../CHANGELOG.md) records delivered features.

## Contributing and planning

- [Quick development guide](../DEVELOPMENT.md)
- [mutex-ai development guide](development.md)
- [Agentic coding setup](agentic-coding.md)
- [VS Code development setup](vscode.md)
- [Project governance](governance.md)
- [Glossary](glossary.md)
- [Implementation roadmap](roadmap.md)
- [Contributor backlog](contributor-backlog.md)
- [Architecture decision log](decisions.md)
- [Website design](https://github.com/himanshu231204/mutex-ai/blob/0f372b4e65b7bf2b5ada4aaf5f5bf760e7bcfa0e/.superpowers/specs/2027-01-01-mutex-ai-pages-design.md)

## Architecture and agents

- [Architecture](architecture.md)
- [mutex-ai high-level design](high-level-design.md)
- [mutex-ai low-level design · ADK and A2A](low-level-design.md)
- [Red, Blue and Purple teams](teams.md)
- [Defining an ADK agent in mutex-ai](agent-definition.md)
- [ADK package layout](agent-layout.md)
- [Dynamic delegation with Google ADK graphs](graph-workflows.md)
- [mutex-ai A2A communication contract](a2a.md)
- [From a security finding to a verified fix](tools.md)
- [Agent API and MCP contracts · v1](api.md)

## Data and execution

- [PostgreSQL persistence design](database.md)
- [mutex-ai entity relationships](erd.md)
- [Case service](case-service.md)
- [Context and memory in mutex-ai](context-memory.md)
- [Read-only connector manager](connector-manager.md)
- [Model routing with LiteLLM](model-routing.md)
- [Central authorization for mutex-ai](policy.md)
- [Distributed execution supervisor](supervisor.md)
- [Distributed cancellation and effect publication](distributed-execution.md)
- [Agent control and layered guardrails](agent-safety.md)

## Quality and release

- [Production readiness](production-readiness.md)
- [Testing strategy](testing-strategy.md)
- [QA Agent Toolkit](qa-agent-toolkit.md)
- [Decision quality and continuous improvement](decision-harness.md)
- [PostgreSQL callback cost](callback-benchmark.md)
- [Dependency and build integrity](dependency-security.md)
- [Release process](release-process.md)

## Operations and security

- [Integrating mutex-ai with your infrastructure](integration-guide.md)
- [Integration Platform high-level design](integration-platform-hld.md)
- [Integration Platform low-level design](integration-platform-lld.md)
- [Configuration reference](configuration-reference.md)
- [Deployment guide](deployment.md)
- [Threat model](threat-model.md)
- [Credential lifecycle](secrets-management.md)
- [Data governance](data-governance.md)
- [Observability](observability.md)
- [Service objectives and agreements](slo-sla.md)
- [mutex-ai incident response](incident-response.md)
- [Response and remediation](operations.md)
- [Disaster recovery](disaster-recovery.md)
- [Troubleshooting](troubleshooting.md)
