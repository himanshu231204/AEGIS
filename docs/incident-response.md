# mutex-ai incident response

Use this runbook for faults or compromise of mutex-ai itself. [Monitored asset response](operations.md) has a separate owner. Only authorized operators may change infrastructure. These are operational requirements for a future pilot.

## Triage and ownership

| Severity | Examples | First decision |
| --- | --- | --- |
| Critical | Tenant crossover, credential disclosure, unauthorized action, audit integrity loss | Page security and incident lead immediately. Suspend affected dispatch and isolate the boundary |
| High | Stale coverage, failed escalation, lost primary, repeated lease failures | Page service owner. Mark coverage incomplete and arrange manual review |
| Degraded | Elevated latency with intact evidence and policy controls | Assign on-call investigation and monitor the agreed escalation deadline |

The incident lead owns decisions and records UTC times. The platform operator performs authorized containment. Security preserves evidence and coordinates privacy review. The communications owner updates affected owners through approved private channels. If the notification path is unavailable, use the prearranged secondary contact. Unassigned contacts block rollout.

## Contain and preserve

1. Confirm the signal independently. Open a restricted record with scope, affected tenants, trace references, first observation and current uncertainty.
2. Pause the affected source or workers, revoke suspect grants, stop new dispatch and reconcile in-flight receipts. Keep unrelated tenant boundaries intact. Do not rely on the affected agent for containment.
3. Preserve audit events, configuration revisions and evidence digests with custodian and access history. Apply holds before routine deletion. Keep raw records out of public issues.
4. Determine the last trusted revision and exposure window. Coordinate [credential rotation](secrets-management.md) or [restore](disaster-recovery.md). Record authorized actions and their results.

## Resume and learn

Require independent verification of identity, denied cross-tenant access, complete audit, current source heartbeat and a successful synthetic trace. Reconcile uncertain effects. Security and the service owner approve staged resumption. Record unresolved gaps, next update time and notification decisions. Conduct a blameless review with a timeline, contributing causes, owners, due dates and synthetic regression cases.

Rehearse a lost heartbeat and a revoked credential in staging. Verify the secondary contact path and capture acknowledgement times. Report sensitive project defects through [private disclosure](../SECURITY.md).
