# Observability

The [current CLI](../aegis_runtime/telemetry.py) emits structured operation logs with trace and span identifiers. It has no default external exporter. The signals below are a proposed pilot contract. Dashboards, alert delivery and authenticated collection still require implementation and rehearsal.

## Signals and response

| Signal | Measurement | Response |
| --- | --- | --- |
| Coverage | Fresh authorized assets divided by expected assets, plus heartbeat age | On missed source window mark stale, notify source owner and suppress unsupported conclusions |
| Queue | Oldest admitted task age and pending count by zone | Compare worker health and leases. Bound admission before deadlines expire |
| Investigation | Completion latency histogram and terminal outcomes by workflow | Trace slow stages and compare to [objectives](slo-sla.md) |
| Authority | Denials by reason, missing audit writes and revocation lag | On lost enforcement or audit suspend dispatch and page security |
| Recovery | Lease changes, repeated deliveries and inconsistent receipts | Fence stale workers and reconcile before retry |
| Model gateway | Duration, timeout, approved alias and accounted usage | Review pool health and remaining budget. Preserve incomplete outcomes |

Allow bounded labels such as zone, registered role, operation and outcome. Keep task IDs in restricted traces only. Exclude evidence, credentials, raw exception text, prompts, tenant names and arbitrary URLs. Propagate correlation across A2A without copying private session state. Keep security audit independent of sampled telemetry.

## Acceptance exercise

Record a baseline with synthetic cases. Disconnect one source, deny a grant, simulate a missing exporter and exhaust a model budget separately. Confirm each alert reaches its owner, duplicates are grouped and a distinct critical signal still pages. Verify recovery notices after fresh evidence arrives. Check the sink for sentinel secrets and missing spans. Store the redacted timeline and acknowledgement delay for [G6](production-readiness.md#release-gates).
