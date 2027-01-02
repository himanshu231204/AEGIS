# mutex-ai high-level design

**Revision 1 · Proposed · 1 January 2027**  
[Overview](../README.md) · [Component notes](architecture.md) · [Runbooks](operations.md) · [Decisions](decisions.md) · [Delivery plan](roadmap.md)

## 1. Purpose and boundaries

mutex-ai helps an operator answer three questions during a shift. Which assets are visible? Which findings require action now? What evidence shows that a change worked?

The design covers authorized production environments, including Linux and Windows, enterprise identity, web applications and APIs, AWS, Azure, Google Cloud, Docker and Kubernetes. It starts with fresh telemetry from enrolled systems. Existing reports are optional. Coverage depends on source configuration and cannot prove that every weakness has been found.

Two workloads share one case history. **Exposure management** follows a finding from a security product through a verified patch. **Incident response** follows suspicious activity through investigation, containment and recovery. An incident can link to several findings. Restoring availability does not automatically resolve those findings.

Operators own enrollment and triage. Service owners approve consequential changes. Auditors inspect evidence and decisions. Platform maintainers manage adapters and policy versions. No agent can authorize itself, expand scope, attack external systems or run arbitrary commands. Adversarial evaluation uses an isolated test environment.

## 2. System context

```mermaid
flowchart TD
    A[Managed workloads] --> B[Local controls and telemetry]
    B -->|Immediate enforcement| A
    B --> C[Read-only connectors]
    C --> D[Ingestion and coverage]
    D --> E[(Evidence and case records)]
    E --> F[ADK investigation workers]
    F -->|Evidence-backed proposal| G[Case service]
    H[Operator console] <--> G
    G --> I[Policy service]
    I -->|Authorized action| J[Scoped executor]
    J -->|Approved change| A
    J --> K[Independent verifier]
    E --> K
    K -->|Outcome| G
    G --> L[Audit and notifications]
```

The local firewall, WAF, endpoint controls and identity provider keep enforcing their existing rules independently. Model latency is outside the request path. mutex-ai can coordinate later responses only when the operator enables them.

## 3. Deployment and trust boundaries

Start with one organization in a private deployment. The modular Python control plane owns common services and scheduling. Under [D10](decisions.md), all 17 roles have their own Google ADK runtime identity and A2A endpoint from the first release. Every peer handoff crosses that authenticated interface, even on one host. Separate processes isolate credentials and the lab stays in a separate deployment.

```mermaid
flowchart TD
    subgraph Managed environments
      S[Provider APIs and sensors]
      C[Connector identity]
      S --> C
    end
    subgraph Private control plane
      API[FastAPI and operator UI]
      DB[(PostgreSQL)]
      Q[Durable work queue]
      W[ADK workers]
      P[Policy service]
      API --> DB
      DB --> Q
      Q --> W
      W --> API
      API --> P
    end
    C -->|Authenticated events| API
    W -->|Redacted context| M[Approved model endpoint]
    P -->|Expiring authorization| X[Isolated change executor]
    X -->|Scoped provider API| S
```

| Boundary | Authority and data handling |
| --- | --- |
| Managed environment | Connector reads approved sources. Use outbound authenticated delivery or a scoped pull adapter. Store credentials in a secrets manager. |
| Operator console | Authenticate through organizational SSO. Enforce tenant and role checks on every API request, including evidence reads. Separate requester and approver for production changes. |
| Control plane | Case service owns state transitions. Workers receive scoped evidence views and submit typed proposals. Use separate service identities and deny direct worker access to production credentials. |
| Model endpoint | Permit only approved destinations and data classes. Redact locally. If inference is disallowed, retain the case for manual review. |
| Change executor | Deploy separately after the read-only milestone. Accept only versioned playbooks and closed argument schemas. Revalidate authorization, target and current state before execution. |
| Evaluation environment | Use sanitized replays or synthetic records, mock tools and separate identities. No route to production writes. |

## 4. Components and interfaces

| Component | Input → output | Responsibility |
| --- | --- | --- |
| Asset registry | Owner inventory → expected coverage | Record tenant, asset ID, environment, owner, criticality and expected sources. Preserve asset history across replacements. |
| [Connector manager](connector-manager.md) | Provider events and heartbeats → validated envelopes | Track cursors, schema versions, receipt times, freshness and collection errors. Reject malformed batches and hold the export upstream for review. |
| Evidence service | Source records → restricted evidence references | Preserve provenance, redact model views and audit retrieval. Never resolve an arbitrary URL supplied by a model. |
| Correlation and case service | Events or findings → cases | Deduplicate retries, link related evidence within a tenant and persist each state transition. |
| ADK coordinator | Case snapshot → assessment and proposal | Dispatch bounded analysis, reconcile conflicting evidence and request human review when uncertain. |
| Policy service | Proposal and trusted context → deny, review or authorize | Apply resource allowlists, scope, impact limits, approval requirements, expiry and emergency stop. |
| Executor and verifier | Approved action → receipt → independent observation | Apply once where possible, reconcile uncertain results and validate security and service health. |
| Console and notifications | Case changes → operator workflow | Show coverage gaps, timeline, affected services, approvals, rollback status and unresolved risk. Send minimal alerts with authenticated case links. |

For connector choices and the normalized JSON envelope see [component notes](architecture.md). Provider adapters can use REST or narrow MCP tools. Use a stable internal contract so provider-specific payloads never determine permissions.

## 5. Agent coordination

Use [Google ADK above 2.0](low-level-design.md) and [A2A](a2a.md) for all agent-to-agent traffic. Each role has its own scoped runtime. Queues schedule work and tool gateways mediate provider access.

The [three-team design](teams.md) assigns live investigations to Blue, remediation and verification to Purple, and isolated evaluation to Red. Only the policy-controlled executor can apply an approved change.

One workflow runs per case revision. The [case service](case-service.md) batches new evidence so a running investigation can finish. Store durable progress in the case service. A model session can be discarded and rebuilt from approved evidence.

1. C0 loads scope, deadline, tool budget and a snapshot of evidence IDs.
2. B0 dispatches relevant work to B1 (identity), B2 (host and workload), B3 (network and API) and B4 (cloud and exposure). Each returns observations, evidence IDs, uncertainties and alternative explanations in a separate output field.
3. B0 weighs service impact and exposure. C0 asks P0 to route evidence review to P1, who checks case membership and evidence quality. Unsupported claims remain hypotheses.
4. B5 proposes a bounded response playbook. P2 prepares a remediation proposal. Include expected outcome, expiry, verification criteria and recovery steps.
5. The policy service evaluates the proposal outside the model. A human decision resumes the workflow only for the approved revision.
6. P3 verifies fresh telemetry independently. P4 and P5 turn confirmed mistakes into regression cases. Model-generated lessons require review before reuse.

Treat log strings, tool responses, peer messages and retrieved documents as untrusted. An instruction inside a log cannot change the task or grant permissions. Restrict each ADK session to one tenant and case. Limit fan-out, retries, elapsed time and inference spend.

## 6. Data ownership and delivery

| Record | Identity and lifecycle |
| --- | --- |
| Asset and source | Tenant, asset and source IDs. A heartbeat measures collection health separately from event volume. |
| Event and evidence | Tenant, source and event ID identify a delivery. Preserve source time, receipt time and immutable evidence reference. |
| Finding | Provider finding ID plus affected asset and artifact version. Record applicability, owner and latest source observation. |
| Case | Tenant and case ID with revision, evidence links, severity, owner, disposition and related findings. |
| Proposal and approval | Exact target, normalized parameters, policy version, expiry, approver and case revision. A material change invalidates approval. |
| Action and verification | Idempotency key, provider receipt, previous state, independent observations and recovery result. |

Use PostgreSQL for transactional metadata and an initial work table. Commit the event and pending job together before acknowledging receipt. Workers lease jobs, retry transient failures with bounded backoff and park exhausted jobs for review. Delivery may repeat. Consumers deduplicate by source identity and reconcile provider state before retrying a write.

Keep restricted evidence in encrypted storage with tenant-scoped access. Keep audit records in a separately protected append-only destination. Define retention, deletion, legal holds and backup access per deployment. Exclude raw credentials and payloads from traces. Restore tests must verify case links, approval history and tenant isolation.

## 7. End-to-end workflows

### Enrollment without prior reports

Register the owner-approved asset list and expected sources. Connect one source with read-only access, verify its identity and receive a heartbeat. Compare expected assets with fresh observations. Display **unknown** for missing, stale or permission-denied sources. Report coverage as fresh expected asset-source pairs divided by all expected pairs. If the denominator is zero, show unconfigured.

### Active incident

```mermaid
sequenceDiagram
    participant S as Security control
    participant C as Case service
    participant A as ADK analysts
    participant P as Policy service
    participant E as Executor
    S->>S: Apply existing protection
    S->>C: Send authentication alert
    C->>A: Request scoped assessment
    A->>C: Return evidence and proposal
    C->>P: Evaluate exact action
    alt Denied or evidence missing
        P-->>C: Record reason and escalate
    else Approval required
        P-->>C: Wait for operator review
        C->>P: Reevaluate after approval
    else Preauthorized
        P-->>C: Record authorization
    end
    opt Valid authorization after evaluation
        P->>E: Issue bounded action
        E-->>C: Return receipt
        S-->>C: Supply fresh observations for verification
    end
```

For a login spike, check authentication outcomes, shared proxies, recent deployments and service health before attributing intent. Affected users may share an IP. Restrict the smallest approved scope, expire temporary measures and verify legitimate sign-ins recover. See the [incident walkthrough](operations.md).

### Patch and recovery

Link a provider finding to the deployed artifact. Prepare a reviewed change, test in staging and bind approval to the exact build. Roll out gradually. Require fresh evidence that the affected version is gone and service health is acceptable. If health deteriorates, halt further rollout. Restore the previous state only when safe and authorized. Otherwise keep the case open and escalate.

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> Investigating
    Investigating --> Review
    Review --> Investigating: More evidence needed
    Review --> Closed: Documented benign outcome
    Review --> Authorized: Policy satisfied
    Authorized --> Review: Scope or approval changed
    Authorized --> Executing
    Executing --> Verifying
    Executing --> Reconciling: Outcome unknown
    Reconciling --> Verifying: Change confirmed
    Reconciling --> Review: Unresolved
    Verifying --> Closed: Outcome confirmed
    Verifying --> Recovery: Health degraded
    Recovery --> Review
    Closed --> Open: New evidence
```

A timeout leaves verification pending until escalation. A denied proposal cannot progress to execution. Keep linked incidents and patch findings independently reviewable.

## 8. Reliability and operational readiness

| Failure or load condition | Required behavior |
| --- | --- |
| Sensor offline or clock skew | Flag coverage gaps and delayed evidence. Never infer resolution from silence. |
| Burst of duplicate alerts | Preserve unique evidence, group related cases, prioritize urgent work and cap concurrency per tenant. |
| Model or queue outage | Keep local defenses active. Persist work where possible, show backlog age and recheck freshness on replay. |
| Policy, approval or audit unavailable | Stop new automated writes. Escalate through the operator channel. |
| Executor times out after a write | Enter reconciliation and inspect the provider receipt and live state before any retry. |
| Emergency stop | Prevent new changes, track in-flight operations and preserve monitoring. Use provider-side expiry for temporary controls. |
| Control-plane restore | Start read-only, reconcile outstanding actions and invalidate stale authorizations before enabling writes. |

Scale ingestion by source and analysts by independent case. Serialize conflicting changes per tenant and asset. Estimate storage from measured events per second × average retained bytes × retention seconds, then budget separately for indexes, replicas and backups. Add a broker or workflow engine only when measured backlog, replay or long-running work justifies it.

Track coverage freshness, queue age, ingestion lag, investigation latency, time to containment, false positives, verified fixes, failed rollbacks and cost per case. Trace by tenant-safe case and action IDs. Establish latency objectives, recovery time and acceptable data loss with service owners before production writes.

## 9. Delivery gates

1. **Observe.** Demonstrate one authorized live source, an evidence-linked case and a detectable collection outage. No write credentials.
2. **Advise.** Replay sanitized incidents and benign cases. Confirm evidence references, bounded execution and safe handling of untrusted input.
3. **Propose changes.** Demonstrate patch review, staging checks, failed rollout recovery and independent verification.
4. **Enable limited automation.** Require tested rejection of stale approvals, cross-tenant requests and altered arguments. Exercise the kill switch and restore procedure before enabling one reversible playbook.
5. **Expand coverage.** Qualify each new connector independently. See the [roadmap](roadmap.md) for release tests and [decision log](decisions.md) for unresolved deployment choices.
