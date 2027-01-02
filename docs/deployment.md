# Deployment guide

Start with the [integration guide](integration-guide.md) to choose a candidate source, rehearse the connector locally and plan read-only qualification.

## Supported local installation

Use a trusted checkout with the [developer prerequisites](development.md). Keep the default offline settings. Run from the repository root.

```sh
make setup
make docs
make dev
make status
```

Expect a passing offline ADK/A2A probe and current migration history for both local databases. Compose provisions PostgreSQL only. It does not launch a fleet of agents. Use `make down` to stop services while retaining volumes. See [troubleshooting](troubleshooting.md) before changing credentials.

## Future read-only pilot

**Blocked until a production runtime and approved deployment artifacts exist.** There is no production profile or supported production install command. Do not expose development Compose, reuse its owner credentials or disable validation.

1. The service owner identifies one tenant, source, asset register, freshness window, reviewer and rollback owner. Record explicit authorization for a bounded source qualification exercise.
2. Platform engineers provision independent operations and lab networks and databases. Separate migration, runtime and audit identities. Deny external ingress and egress by default. Allow only approved authenticated peers, storage, telemetry and reviewed model destinations.
3. Verify signed immutable artifacts, workload identity and trust pins. Restore a backup in isolation and rehearse forward migrations against a disposable copy. Record schema compatibility and recovery time.
4. In staging run the [test matrix](testing-strategy.md). First use synthetic evidence and offline models. Verify that no mutation tools are available to the pilot and the lab cannot reach operations.
5. Under the separate source approval, validate one read-only feed and its disconnect alarm. Redact the trace and complete the [release gates](production-readiness.md). Do not expand access on a failed or skipped gate.
6. After approval, start with the single approved scope. Compare coverage, errors, latency and reviewer delivery against the signed objectives for the agreed observation window. Record the go or stop decision before widening scope.

## Stop and recover

On missing audit, unexplained egress, scope error or duplicate effect, suspend intake and dispatch, revoke affected grants, fence outstanding workers and preserve receipts. Follow [incident response](incident-response.md). Restore the previous verified application and configuration only if schema compatible. Otherwise follow [database recovery](disaster-recovery.md). Verify isolation, freshness and one synthetic investigation before owner-approved resumption.
