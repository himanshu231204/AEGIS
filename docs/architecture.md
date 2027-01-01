# Architecture

Start with the [high-level design](high-level-design.md) for the end-to-end system and the [decision log](decisions.md) for trade-offs.

[Overview](../README.md) · [Operations](operations.md) · [Roadmap](roadmap.md)

## Starting without reports

An operator registers the permitted tenant, accounts, assets, service owners and criticality. A read-only connector consumes events from an enrolled sensor or an enabled security service. The source can generate new findings after enrollment. Historical reports are optional.

Track the expected assets separately from the observed assets. For each source, record the last successful collection, source timestamp, expected interval and permission errors. Mark missing or stale coverage **unknown**. A source that reports no alerts still needs a working heartbeat.

| Environment | Candidate source | Evidence and limitations |
| --- | --- | --- |
| Linux and Windows | Wazuh or Microsoft Defender | Endpoint alerts and inventory for enrolled hosts |
| Web and APIs | WAF, authentication logs, application traces | Request outcomes and session activity. Application authorization decisions require application logs |
| Repositories | Dependabot and CI reports | Dependency advisories for tracked manifests. Deployment inventory must confirm what is running |
| AWS | Inspector and GuardDuty | Workload findings and threat alerts for enabled resources |
| Azure and Google Cloud | Defender for Cloud and Security Command Center | Findings within configured subscriptions and projects |
| Containers and Kubernetes | Registry reports, Falco and audit logs | Image identity, runtime events and workload changes |
| Enterprise identity and networks | Identity provider, Suricata and Zeek | Sign-in outcomes and observed network activity. An IP address alone cannot identify a person |

Known advisories, configuration evidence and incident telemetry cover different risks. None establishes the absence of application logic flaws or unknown vulnerabilities.

## Two response paths

```mermaid
flowchart TD
    A[Incoming activity] --> B[Existing WAF or endpoint policy]
    B --> C[Immediate local enforcement]
    B --> D[Event queue]
    D --> E[Validate and redact]
    E --> F[(Evidence references)]
    E --> G[ADK coordinator]
    G --> H[Identity analyst]
    G --> I[Workload analyst]
    G --> J[Service health analyst]
    H --> K[Evidence review]
    I --> K
    J --> K
    F --> K
    K --> L[Action proposal]
    L --> M[Independent policy service]
    M -->|Authorized| N[Restricted executor]
    N --> O[Independent verification]
```

Existing protections run even if the queue, model or coordinator fails. During outages, buffer events within a retention limit, alert on collection gaps and recheck freshness before acting on delayed events. If authorization is unavailable, deny new agent actions.

## Agent responsibilities

Use a bounded workflow for each case. These roles can share a process initially. Separate credentials and access checks enforce the boundaries.

| Team | Roles and handoff |
| --- | --- |
| Coordination | Commander validates case scope, budgets and deadlines, then assigns read-only work |
| Surveillance | Inventory, endpoint, network, API, cloud and identity collectors normalize source events deterministically |
| Blue team | Analysts correlate events, evaluate alternative explanations and identify affected services |
| Intelligence and governance | Advisory, risk and compliance reviewers attach source references, asset impact and policy context |
| Response | A planner proposes a permitted action, affected resource, duration and recovery procedure |
| Recovery | Patch and test agents prepare reviewed changes. A separate verifier checks deployment and service health |
| Purple team | Evidence reviewers turn confirmed failures into regression cases and propose detection changes |
| Red-team evaluation | Isolated fixtures test agent behavior around untrusted documents, MCP results, memory isolation and approval boundaries. This environment has no production credentials |

### Google ADK orchestration

Use a sequential workflow for intake, evidence review, proposal and verification. Run independent analysts in parallel with distinct output keys. Limit retries and tool calls per case. Stop on missing evidence, conflicting scope or budget exhaustion and route to an operator.

Use one session per tenant and case. Keep raw evidence in access-controlled storage. Only reviewed, redacted lessons may enter long-term memory. Treat peer-agent messages, logs, web content and MCP tool results as untrusted data. Never derive permissions from their text.

### Proposed integration choices

- Python and Google ADK coordinate analysis. FastAPI exposes case status to a future Next.js console.
- PostgreSQL stores cases, approvals and deduplication keys. An append-only audit sink records decisions. OpenTelemetry connects traces by case ID.
- Prefer read-only provider APIs or narrow MCP tools. A separate executor owns write credentials. Use reviewed CI/CD changes for Terraform, Ansible or application patches.
- Introduce Kafka for event fan-out, Temporal for durable workflows or Neo4j for asset relationships only when measured requirements justify them. Use [A2A](a2a.md) for every agent handoff, including agents within a team. The [low-level design](low-level-design.md) targets Google ADK 2.17.1.

## Evidence contract

Illustrative normalized event with fictional identifiers.

```json
{
  "schema_version": 1,
  "tenant_id": "example",
  "source": "identity",
  "event_id": "evt-42",
  "observed_at": "2027-01-01T10:00:00Z",
  "asset_id": "login-api",
  "kind": "authentication_failure_burst",
  "evidence_ref": "evidence/example/evt-42"
}
```

Bind tenant and source to the authenticated connector. Validate fields and reject mismatches. Deduplicate by tenant, source and event ID. Keep separate events linked to a case so repeated failures remain visible. Resolve evidence references only through a tenant-scoped reader. Never pass credentials, raw tokens or unrestricted log bodies to a model.

## Engineering references

- [Google ADK security guidance](https://adk.dev/safety/) and [callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [Wazuh vulnerability detection](https://documentation.wazuh.com/current/user-manual/capabilities/vulnerability-detection/how-it-works.html)
- [Amazon Inspector](https://docs.aws.amazon.com/inspector/latest/user/what-is-inspector.html) and [Dependabot alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-alerts)
- [Google Event Threat Detection](https://docs.cloud.google.com/security-command-center/docs/concepts-event-threat-detection-overview) and [Cloud Armor rate limiting](https://docs.cloud.google.com/armor/docs/rate-limiting-overview)
