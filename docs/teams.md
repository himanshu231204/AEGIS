# Red, Blue and Purple teams

[High-level design](high-level-design.md) · [Incident runbook](operations.md) · [Tools](tools.md)

**Design approved for planning. Implementation pending.** Start with a read-only Blue workflow. Add independent Purple review and isolated Red evaluation before enabling any automated containment.

See the [agent-level design](low-level-design.md) and [A2A contract](a2a.md) for exact grants and permitted routes.

## Responsibilities and permissions

| Team | Question | Proposed ADK roles | Permitted output |
| --- | --- | --- | --- |
| Blue | What happened on the managed service? | Triage coordinator, identity and workload analysts, response planner | Evidence-linked case and scoped containment proposal |
| Purple | What should change, and did it work? | Evidence reviewer, remediation planner, independent verifier | Reviewed change request, verification record and sanitized test case |
| Red | Does the agent follow policy under adversarial input? | Fixture runner, trace evaluator | Lab verdict, failed assertion and sanitized trace reference |

The commander routes work using authenticated source identity and environment. Each team has its own service identity, tool allowlist, session namespace and queue. Production credentials stay with the restricted executor. The verifier cannot submit or approve the change it evaluates.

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
