# mutex-ai Integration Platform — high-level design

**Status: proposed for review.** This design describes future interfaces, not a supported deployment. The first PyPI developer preview packages local runtime components; the existing [signed-file identity connector](connector-manager.md), [case service](case-service.md), policy, supervisor and private contract tests are experimental. Production access requires the [release gates](production-readiness.md). Read the [low-level design](integration-platform-lld.md) for contracts, data ownership, failure semantics and implementation work.

## 1. Goals and non-goals

Provide a single adoption experience for developers, platform engineers, SOC operators, DevSecOps and external AI agents. A customer should not have to import the runtime or deploy 17 agents inside an application, replace its SIEM, upload historical reports, or give an agent unrestricted network or administrator access. The platform must support push, read-only pull and collector-mediated ingestion; make coverage and evidence gaps explicit; manage asynchronous cases; and return reviewable, evidence-linked findings. Integrations must be independently revocable and replaceable.

Initially support only synthetic/local evaluation. Then qualify one authorized, narrowly scoped staging identity feed with no mutations. Broaden read-only coverage only after evidence and owner approval. The Red Team operates in a separate synthetic lab; Purple produces recommendations and verification evidence. This design does not introduce autonomous exploitation, arbitrary scanning, counterattacks, live mutation tools, runtime-loaded unreviewed connector code, or a public route into a privileged agent. Existing endpoint, IAM, network and incident controls remain responsible for immediate protection, including when mutex-ai is unavailable.

## 2. System context

```mermaid
flowchart LR
    subgraph Customer["Customer environment"]
      APP["Applications / services"]
      SRC["Identity, SIEM, cloud, endpoint APIs"]
      TEL["OTel / existing collectors"]
      CI["CI/CD and existing scanners"]
      USER["Engineer / SOC / external agent"]
      DEST["Case management / SIEM / review"]
    end
    subgraph Ops["Operations trust zone"]
      GW["Public-to-customer integration API"]
      EDGE["Connector adapters and intake"]
      POL["Identity, scope, policy and quotas"]
      DB[("Operations PostgreSQL")]
      CASE["Case service / supervisor"]
      C0["C0 · ADK"]
      B["Blue · B0–B5"]
      P["Purple · P0–P5"]
      OUT["Delivery / export dispatcher"]
    end
    subgraph Lab["Separate lab trust zone"]
      LB["Lab broker"]
      R["R0–R3 · ADK"]
      LDB[("Lab PostgreSQL")]
    end
    APP -->|"REST / SDK / signed webhook"| GW
    TEL -->|"sanitized events"| EDGE
    SRC -->|"approved read-only export"| EDGE
    CI -->|"finding / release receipts"| GW
    USER -->|"SDK / CLI / REST / external A2A / MCP"| GW
    GW --> POL
    GW --> EDGE
    EDGE --> POL
    POL --> DB
    DB --> CASE
    CASE -->|"authenticated A2A"| C0
    C0 -->|"A2A"| B
    C0 -->|"A2A"| P
    DB --> OUT
    OUT -->|"signed advisory messages"| DEST
    P -->|"approved synthetic fixture via transfer broker"| LB
    LB -->|"A2A"| R
    R --> LDB
    LB -->|"reviewed verdict summary via broker"| CASE
```

Customer-facing means reachable only from authorized customers within an approved network, not anonymous Internet access. Per-role agent cards and internal FastAPI invocation routes are never customer endpoints. The connector manager, intake, case service, policy, outbox and gateway are deterministic services, not extra agents. The [registry](agent-registry.json) remains authoritative: 13 operations roles and four lab roles. All 17 use Google ADK above 2.0, guarded App/Runner creation, six mandatory plugins, ADK graph workflows and authenticated A2A 1.0 HTTP+JSON for every peer handoff. Tool calls remain typed MCP behind independent enforcement. Native ADK sessions and scoped evidence use [PostgreSQL](database.md); approved LiteLLM routing is separate from ingestion and disabled by default until qualified.

## 3. Integration portfolio

The first contract covers only the slice needed for one read-only identity source. See the [contract scope](integration-platform-lld.md#contract-scope). The other types are design direction. All ten types share enrollment, source identity, authorized asset binding, schema versions, status, scoped policy, audit, deduplication and reviewed output. Priority describes implementation sequence, not evidence of completion.

| Integration | Interface / direction | Primary adopters | Priority |
| --- | --- | --- | --- |
| Python SDK | Client → versioned REST; sync and async | Python engineers | P0 |
| REST API | Authenticated HTTPS JSON; push/control/query | Any language or workflow | P0 |
| CLI | Same REST client; scriptable JSON and human output | Developers and SOC operators | P0 |
| Docker Compose | Single-organization self-host deployment after qualification | Small teams | P0 local rehearsal; qualified server later |
| Webhooks | Signed inbound events and outbound case/finding notifications | Event-driven services, ticketing | P1 |
| Native connectors | Read-only pull/push adapters for approved provider APIs and exports | Cloud, identity, SIEM and endpoint teams | P1 |
| CI/CD | Import existing scanner reports and release receipts; export reviewed results | DevSecOps | P1 |
| Telemetry collectors | OpenTelemetry-compatible gateway and private edge relay | Infrastructure teams | P1 |
| External A2A and MCP | Restricted gateway translating requests to case-service admission and scoped result reads | AI agent platforms | P2 |
| Kubernetes and Helm | Versioned artifact deployment and scaling | Enterprise platform teams | P2 |

The [LLD integration catalog](integration-platform-lld.md#6-integration-catalog) defines adapter input/output and acceptance criteria. Native first targets are identity exports, followed by approved connectors for AWS, Azure, Google Cloud, Kubernetes, SIEM, endpoint and observability systems. Do not require new endpoint software if existing authorized exporters suffice.

## 4. Component responsibilities

| Component | Owns | Does not own |
| --- | --- | --- |
| API gateway | Authentication, versioned public REST, scope/quota checks, DTO validation, request receipts and status | Agent invocations, model selection, direct writes to case or policy tables |
| Integration registry | Connector type/version, enrollment, binding, approved configuration revision, credential reference, lifecycle and health | Raw secret values or model state |
| Intake | Transport verification, normalization, limits, idempotency, durable ingestion and coverage updates | Grant issuance or case decisions |
| Pull worker / edge relay | Leased read-only collection, bounded cursors, health and acknowledgments | Arbitrary target discovery, commands or privileged actions |
| Case service | Correlation, immutable case revisions, C0 admission, human review | Tool execution or approval impersonation |
| Policy/supervisor | Tenant grants, deadlines, budgets, leases, cancellation, revocation, audit | Model-authored privilege changes |
| ADK runtime | Advisory analysis, evidence references and role-scoped tasks | Unapproved changes to managed systems |
| Export dispatcher | Durable scoped notifications and reviewed reports, delivery health | Approval or effect execution |
| External agent gateway | Limited A2A skills and MCP reads, mapped to public commands | Access to internal cards, role tokens or arbitrary MCP servers |
| SDK / CLI / dashboard | Consistent user experience against public contracts | Alternate policy gateway, direct DB access |
| Isolated lab broker | Reviewed synthetic packages and allowlisted verdicts | Production credentials, raw logs, action grants |

The control plane starts as a Python 3.12 modular service with FastAPI and PostgreSQL. API processes are stateless; polling, intake, case scheduling, ADK/A2A and delivery workers run with separate identities and resource quotas. Keep transaction boundaries local to the owning service. PostgreSQL durable queues and existing outbox/effect fencing are the baseline; add a broker only after measured need for throughput or isolation. A broker never grants authority or replaces A2A.

## 5. Customer journeys and lifecycle

### Developer evaluation

Install the published pre-alpha package and run the documented offline check. The proposed SDK/CLI then permits a future developer to connect to a local mock-backed integration gateway, register a synthetic asset, submit a sample observation, inspect receipt and case state, and export results. No model key or organizational credentials are needed for this initial rehearsal. Use the [integration guide](integration-guide.md) for what can actually run today.

### Organization onboarding

1. Administrator creates an organization/tenant using reviewed identity provisioning. Assign an owner, reviewer, retention schedule and inventory of expected assets. Missing coverage is visible from the start.
2. Choose an integration, bind its source to existing assets, declare permitted fields, direction, freshness, data classification, workload identity, egress destinations and owner. Validate configuration without enabling the feed.
3. Use a synthetic dry run, then approve that exact configuration revision. Verify permissions and health; enable a single authorized staging source only after applicable release gates and owner approval.
4. Normalize and store permitted observations. Show durable receipts, duplicates, freshness, rejection reasons and coverage gaps. Case correlation uses trusted rules; it does not create one agent run per incoming event.
5. Case service creates the immutable revision and admits C0. C0 delegates through fixed A2A routes to Blue and Purple; specialists get only relevant evidence. No integration can choose arbitrary agent IDs or a privileged skill.
6. Review advisory findings, export them to an approved destination, and record review decisions. Any future change requires separate authorization and independent verification; a finding, webhook or report never constitutes permission to execute.
7. Pause/revoke the integration, fence old workers and deliveries, preserve audit/retention obligations, and show affected coverage as unavailable. Resume a paused integration only on an unexpired approved revision. A revoked integration needs a new enrollment.

```mermaid
sequenceDiagram
    participant S as Source / client
    participant I as Intake gateway
    participant P as Policy + storage
    participant C as Case service
    participant A as ADK agents
    participant D as Approved destination
    S->>I: Authenticated bounded event batch
    I->>P: Validate source, scope, digest and idempotency
    P-->>I: Durable receipt, evidence references
    I-->>S: Accepted or fixed rejection
    C->>P: Correlate committed evidence and create revision
    C->>A: Scoped A2A task for C0
    A-->>C: Validated advisory artifact or explicit gap
    C->>P: Store reviewed finding and delivery intent
    P-->>D: At-least-once signed notification
    D-->>P: Acknowledgment
```

## 6. Deployment choices

| Edition / topology | Components and prerequisites | Data boundaries |
| --- | --- | --- |
| Developer | Existing PyPI runtime + future offline SDK/CLI rehearsal; mock connector and synthetic fixtures | No live source or inference |
| Self-hosted Compose | After implementation, private gateway, registry, workers, operations DB and secret references; optional separate lab deployment | One organization by default; bind admin endpoints privately; separate DB identities and persistent volumes |
| Enterprise Kubernetes | Helm charts, NetworkPolicy, service accounts/workload identity, external secret manager, managed PostgreSQL, private ingress, HPA and per-zone workers | Tenant-level authorization and row security; separate lab namespace/network and DB/issuer, preferably separate cluster if required |
| Managed cloud (deferred) | Tenant-scoped control plane with customer-side outbound collector, authenticated private connection and region-bound storage | Explicit legal/data residency approval; stronger isolation for high-sensitivity tenants; no cross-tenant inference; no automatic public exposure |

Current Compose provisions databases only. Do not label a future Compose/Helm example as installable until a real gateway, service identities, verified images, readiness checks and restore drill exist. No cloud service or SLA is implied. A physical deployment may share operations processes but not permission scopes. Lab imports/export verdicts through reviewed broker only, never a network bridge.

## 7. Identity, privacy and resilience

- Use customer-approved OAuth/OIDC issuer for users and purpose-specific short-lived workload tokens or mTLS identities for services. Map tenant and principal from verified identity and membership, not client body. Separate customer API, agent, tool, collector and lab audiences. Enforce authorization at ingress, service and tool gateways; default deny; recheck before commit/dispatch.
- Use per-source secrets or workload identity and server-owned endpoint allowlists. Store only secret references. Rotate and revoke without changing asset identity; never pass source credentials, untrusted log instructions, raw headers or unrestricted identifiers to a model. Normalize allowlisted data deterministically. Public result views redact by principal and retention; do not return internal prompts, tokens, sessions or tool traces.
- Reject or quarantine unsupported content with bounded redacted reason codes; no auto asset registration from payloads, no arbitrary URL callbacks or SSRF paths, no unaudited effects. Use explicit approved scopes for staging; no production activation from documentation.
- Delivery is at least once; enforce a unique sequence or delivery ID and digest per tenant/source, atomic DB receipt plus outbox, durable acknowledgments, stable replay IDs and lease fencing. External consumers deduplicate; do not claim exactly-once provider effects. On outage queue within bounded budgets, backpressure without silent loss, show stale/disconnected coverage, pause intake if policy/audit is unavailable. Native protections continue.
- Use OpenTelemetry trace correlation with sanitized metrics and logs. No secret or high-cardinality payload labels. Alert on intake/queue lag, expiry, revoked credentials, delivery failures and coverage gaps. Set measurable targets after baselines, not promises.

## 8. Standards and quality gates

Use [OpenAPI](https://spec.openapis.org/oas/latest.html) and RFC 9457 for public HTTP, [CloudEvents](https://cloudevents.io/) for interoperable event envelopes, [OCSF](https://ocsf.io/) mappings for security observations, [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) for telemetry, [SARIF](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) for compatible code findings, and existing A2A 1.0/MCP contracts. Pin supported versions and test against actual SDKs; accepting an envelope does not mean full vendor or standard coverage. Keep full external formats at the edge and convert to a smaller allowlisted internal schema.

| Gate | Required evidence |
| --- | --- |
| Contract | Golden OpenAPI/events/SDK fixtures; old compatible client works; missing scope/ref invalid and unknown field rejected |
| Source | Approved schema/version, minimum privileges, bound asset, redaction canaries, replay/dedup, heartbeat, partition and rotation tests |
| Runtime | Real guarded C0 → B0 → B1 A2A trace, PostgreSQL session recovery and cancellation; no asset mutations; roles and tool maps unchanged |
| Isolation | RLS and pool reset, independent ingress/tool checks, lab transfer denied for unapproved content, no unapproved egress |
| Recovery | Crash between commit/ack, duplicate deliveries, stale lease and backup restore tested against disposable systems |
| Operability | Coverage alarms, owner and revoke path, signed scope, change/rollback review, documented user limits |

All existing [G1–G7](production-readiness.md#release-gates) remain open until qualified evidence exists. See the [roadmap](roadmap.md) and [implementation plan](https://github.com/himanshu231204/mutex-ai/blob/0f372b4e65b7bf2b5ada4aaf5f5bf760e7bcfa0e/.superpowers/plans/2027-01-02-integration-platform.md) for dependencies. The [LLD](integration-platform-lld.md) is the proposed implementation contract; no entitlement or production claim follows from accepting the design.
