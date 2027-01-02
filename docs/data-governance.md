# Data governance

The privacy lead and tenant owner must approve a data register before collection. Record purpose, authority, classification, owner, processing region, recipients, maximum age, deletion mechanism and hold authority per dataset. An undefined policy blocks ingestion or export. The repository assigns no universal retention period.

| Data | Permitted use | Required handling |
| --- | --- | --- |
| Source evidence | Scoped investigation | Verify provenance, encrypt in tenant storage and pass references instead of raw events |
| ADK sessions and context | Current task and revision | Isolate roles and zones, minimize fields, expire temporary state and recheck grants on resume |
| Durable memory | Reviewed knowledge | Require provenance, reviewer, expiry and withdrawal handling per [memory design](context-memory.md) |
| Model input and output | Approved inference only | Enforce region and retention on every route and retry. Exclude secrets and unapproved personal data |
| Audit and receipts | Accountability and reconciliation | Protect separately, limit readers and record access. Never rewrite committed history to hide a correction |
| Lab fixtures | Offline evaluation | Accept reviewed synthetic material only. Reject raw production records and credentials |
| Backups | Recovery | Encrypt separately, record expiry and reapply deletions after restore |

## Lifecycle controls

1. Map each field to a documented purpose. Drop unnecessary identifiers before persistence and check redaction with synthetic canaries.
2. Resolve tenant, region and purpose at every read or export. Deny missing scope and record a minimal reason. A provider or region change needs a new review.
3. On expiry or approved deletion, check active holds first. Stop further reads, remove eligible records and derived copies including caches, indexes and memory. Track deferred backup expiry and keep a minimal deletion receipt.
4. For a hold, record authorizer, affected scope and review date. Suspend deletion only for covered records. On release, resume the schedule and verify completion.
5. After recovery, apply the deletion ledger before enabling access. Verify a held fixture remains and an expired fixture cannot be recalled.

Test the lifecycle in isolation before [G4](production-readiness.md#release-gates). A failed redaction or unexpected destination triggers [incident handling](incident-response.md).
