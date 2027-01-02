# Production readiness

**Decision — blocked.** Phase 0.5 defines the evidence required for a release. The current executable supports offline and local development only. A green documentation check establishes consistency, never permission to connect a source. Start with the [engineering handbook](README.md) and [product roadmap](roadmap.md).

## Release gates

All rows below are open. Evaluate one immutable revision, environment and scope at a time. The release lead records pass, fail, blocked or skipped against each row. Any result other than pass blocks the applicable scope. An approval for read-only monitoring excludes response actions.

| Gate | Accountable reviewer | Evidence needed before a read-only pilot |
| --- | --- | --- |
| G1 Build | Release lead | Clean locked build, passing CI without skipped required tests, reviewed dependency inventory, artifact digest and signature verification per [release process](release-process.md) |
| G2 Identity | Security lead | All 17 guarded ADK roles, authenticated A2A peer and tenant isolation tests, expired grant rejection, revocation during execution and [rotation rehearsal](secrets-management.md) |
| G3 Investigation | Runtime lead | C0 → B0 → B1 trace with authorized evidence, duplicate suppression, restart from PostgreSQL, explicit stale-source gap and zero asset mutations |
| G4 Boundaries | Privacy and security leads | [Threat review](threat-model.md), approved data schedule, lab isolation, prohibited egress and secret canary tests, approved model route or documented offline scope |
| G5 Recovery | Database owner | Independent-host failure, partition and primary promotion tests, verified restore within agreed objectives and no duplicate committed receipts per [recovery plan](disaster-recovery.md) |
| G6 Operations | On-call lead | Named service owner, real read-only source qualification under separate authorization, tested disconnect alarm, signed [objectives](slo-sla.md), load report and incident exercise |
| G7 Decision | Release lead and service owner | Accepted residual risks, scoped rollout and rollback rehearsal, explicit expiry, reviewed evidence from G1–G6 |

## Integration platform scope

Future customer-facing APIs and connectors additionally require the contract, source, isolation, recovery and operability evidence in the [Integration Platform HLD](integration-platform-hld.md#8-standards-and-quality-gates) and [LLD test matrix](integration-platform-lld.md#10-test-and-delivery-matrix). Release gates G1–G7 are unchanged; a passing local interface test or connector dry run grants no live access. The first pilot remains a single read-only, owner-approved source.

## Evidence record

Copy this block into the private release record for each gate. Publish only a redacted summary. Never use production data in repository tests.

```text
Gate and scope =
Commit, lock digest, artifact digest and configuration revision =
Environment, region, test date and reviewer =
Expected result and threshold =
Observed result, sample size and skipped checks =
Restricted evidence reference =
Decision and reason =
Remaining risk, owner and expiry =
Rollback trigger and last verified revision =
```

Invalidate affected results when code, configuration, data boundary or dependencies change. Recheck all gates before expanding the tenant or provider set. A failed isolation check, unauthorized effect or secret disclosure stops rollout immediately and starts [incident response](incident-response.md).

## Separate write approval

A future change executor requires a separate release decision with an approved action catalog, expiring scope, independent human authorization, fenced idempotent receipts, tested rollback and P3 verification. A model recommendation, a lab verdict or a successful pilot cannot grant this authority.
