# Disaster recovery

**Qualification pending.** The [worker failover test](distributed-execution.md) exercises worker loss with a surviving database. Database promotion, partition recovery and backup restoration each need separate evidence. Never run destructive drills against a serving database.

## Prepare

The database owner records approved [recovery targets](slo-sla.md), dependencies and contact paths per zone. Maintain encrypted backups and transaction logs in a separately administered location. Inventory the schema ledger, case and session data, receipts, audit references, evidence objects and configuration revisions. Keep decryption access separate. Verify backup integrity and retention on every scheduled run. Alert on a missing recovery point.

## Restore rehearsal

1. Select a known-good backup and target time. Record the incident start, last known committed canary, backup ID and expected schema revision. Provision an empty, network-isolated destination with dispatch and outbound providers disabled.
2. Restore the correct zone using the database provider's reviewed restore procedure. Replay logs to the target time. Restore matching evidence objects, permissions and trust configuration without reviving compromised identities.
3. Compare migration checksums, role counts, tenant policies and evidence digests. Trace a case through approvals, task revisions, session events and effect receipts. Verify a second tenant cannot read it.
4. Fence the old primary and invalidate old worker leases before enabling a replacement. If fencing cannot be demonstrated, stop. Reconcile uncertain effects with the authoritative receipt store before considering retries.
5. Run a synthetic read-only investigation. Measure recovery time to validated service and the gap between failure and the latest recovered commit. Record missing records and compare both measurements with signed targets.
6. Require the database owner and incident lead to approve a cutover. Keep the old store isolated for investigation. In a drill, destroy only the disposable copy under the approved data schedule.

## Failure matrix

| Drill | Stop condition |
| --- | --- |
| Worker exits after commit | Duplicate effect, missing receipt or unexpected reassignment |
| Network partition | Two writers accepted or a stale lease succeeds |
| Primary promotion | Unknown writer identity or unreconciled acknowledged commits |
| Point-in-time restore | Broken evidence links, tenant crossover or missed recovery target |

Capture topology, versions, durations, deviations and reviewer in [G5 evidence](production-readiness.md#evidence-record). Repeat after storage, migration or fencing changes. A failed rehearsal blocks release.
