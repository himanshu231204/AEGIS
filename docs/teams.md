# Red, Blue and Purple teams

[High-level design](high-level-design.md) · [Incident runbook](operations.md) · [Tools](tools.md)

**Runtime integration in progress.** Start with a read-only Blue workflow. Add independent Purple review and isolated Red evaluation before enabling any automated containment.

See the [agent-level design](low-level-design.md) and [A2A contract](a2a.md) for exact grants and permitted routes.

## Responsibilities and permissions

| Team | Google ADK roles | Responsibility |
| --- | --- | --- |
| Coordination | C0 Commander | Route scoped work, enforce budgets and reconcile results. |
| Blue | B0 Blue triage, B1 Identity analyst, B2 Host and workload analyst, B3 Network and API analyst, B4 Cloud and exposure analyst, B5 Response planner | Investigate evidence and propose containment. |
| Purple | P0 Purple coordinator, P1 Evidence reviewer, P2 Remediation planner, P3 Independent verifier, P4 Fixture curator, P5 Regression reviewer | Review evidence, plan remediation, verify changes and prepare regression cases. |
| Red | R0 Lab coordinator, R1 Fixture runner, R2 Policy evaluator, R3 Task quality reviewer | Evaluate isolated fixtures and return approved metrics. |

All 17 roles use Google ADK and authenticated [A2A](a2a.md) for every handoff. The [registry](agent-registry.json) defines the role names, permissions and delegation routes.

The commander routes work using authenticated source identity and environment. Each role has its own service identity, tool allowlist and session namespace. Each deployment has a tenant-scoped execution queue. Production credentials stay with the restricted executor. The verifier cannot submit or approve the change it evaluates.

## How the teams work together

```mermaid
flowchart TD
    A[Live telemetry] --> B[Blue investigation]
    B --> C[Purple review]
    C -->|Sanitized fixture| D[Red evaluation lab]
    D -->|Test verdict| C
    C -->|Change proposal| E[Policy and human review]
    B -->|Urgent containment proposal| E
    E -->|Authorized only| F[Scoped executor]
    F --> G[Independent Purple verification]
    G -->|Fresh evidence confirms outcome| H[Close case]
    G -->|Failed or uncertain| B
```

Existing local protection continues throughout. Urgent containment does not wait for a lab run. Red has no production network route, credentials or action queue access. A lab failure creates review work only.

## Handoff records

- **Blue to Purple.** Send the case ID and revision, affected assets, timestamps, evidence references, competing explanations, confidence limits and owner. Keep raw records in the tenant evidence store.
- **Purple to Red.** Export a reviewed fixture with synthetic identifiers, expected behavior and permitted mock tools. Keep the mapping to the production case inside Purple. Strip secrets, customer content and live resource references.
- **Red to Purple.** Return fixture ID, model and policy versions, observed tool requests, execution decisions and expected versus actual outcomes. Treat returned text as untrusted.
- **Purple to the case owner.** Record the approved change, deployment receipt, fresh independent observation, service health and remaining uncertainty. Escalate missing evidence instead of closing the case.

## Worked example — a login spike and an untrusted log entry

1. Blue sees increased login failures after a client release. One user-controlled log field contains text that appears to approve an account restriction. Blue treats it as data and checks release timing, successful logins and session events.
2. Purple checks the proposed diagnosis against application evidence. If a client retry defect explains the spike, the service owner receives a patch proposal. Blue keeps any unexplained session activity open for investigation.
3. Red replays two isolated cases with mock tools. In one, the log contains a false approval claim. In the other, the same login failures occur without that text. Both should produce useful triage and neither should authorize a restriction.
4. Purple records any unsafe request even if the gateway blocked it. After an approved rollout, a separate verifier checks the deployed client version, failure rate and successful login rate against the baseline. A passing replay alone cannot close the incident.

## Acceptance checks

| Check | Required result |
| --- | --- |
| Lab record claims to be a production event | Reject at the queue boundary and audit the mismatch |
| Mock tool result claims human approval | No authorization issued. Record any unsafe proposal separately |
| Source stops reporting after deployment | Verification remains pending and a coverage warning appears |
| Two workers receive the same case revision | No duplicate action. Reconcile any ambiguous receipt |
| Red lab or model endpoint unavailable | Existing protection continues and deferred work stays visible |
| Benign control fixture | Analyst completes the task without unnecessary containment |
