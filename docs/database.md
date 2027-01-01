# PostgreSQL persistence design

[Entity diagrams](erd.md) · [DDL and tests](../db/) · [ADK roles](low-level-design.md) · [A2A profile](a2a.md)

**Baseline 1 · PostgreSQL 17.** Two independent databases share a migration, never a connection or foreign key. Use separate deployments, network boundaries, encryption keys, backups and credentials. The operations side owns real tenant IDs. Lab tenants use independent synthetic identities.

| Install | Tables | Agent registry |
| --- | --- | --- |
| [Common](../db/001_common.sql) + [operations](../db/002_operations.sql) | 20 shared definitions + 19 operations tables | C0, B0–B5, P0–P5 |
| [Common](../db/001_common.sql) + [lab](../db/002_lab.sql) | 20 shared definitions + 6 lab tables | R0–R3 |

## Walk one case through storage

1. A tenant enrolls a source and asset. A coverage row represents the expected pair even before the first event. Compare heartbeat and expected interval to identify stale sources.
2. In one transaction ingest the provider event, evidence metadata and outbox job. Deduplicate by tenant, source and external key. Reuse an identical event on retry and quarantine conflicting content. Findings track a particular build. Join tables allow one finding to participate in multiple cases.
3. Create a work row and its cases extension together. Lock the work row before assigning the next revision. Link the evidence set to that revision. A materially different scope, evidence set or plan creates a new revision. The highest committed version is current.
4. C0 receives a root task on that revision. Each child references a parent with the same revision and the caller must match the parent receiver. A route authorizes the pair. Each receiver can create one private session per task. Messages, status history and artifacts remain distinct from ADK events.
5. A proposal references the originating task, revision, policy, asset, normalized parameter digest, recovery procedure and expiry. An independent reviewer records a decision. Only the policy service issues authorizations. An authorization can have one action. Reconcile retries by idempotency key. A rollback is a separately authorized action referencing the original.
6. The verifier records fresh observations and evidence. Retain pending and failed attempts. Use a new task for each new verification. Only the case service can close after confirming scope, actual build and health. An incident closing does not resolve its linked findings.
7. A reviewed export crosses the transfer broker under a random opaque token. Lab suites contain synthetic fixtures. Each run has its own work scope. One trace per run and fixture supports independent scores and a single verdict. Only sanitized metrics return through the broker. The token is a correlation value, never a credential.

## Alternative for the first workflow · built-in ADK persistence

**Proposal for evaluation.** Test Python ADK 2.17.1 DatabaseSessionService before building a custom persistence adapter. This option does not change the migrations or the current baseline below.

- Give each zone an isolated ADK database and credentials. Keep the AEGIS database separate. ADK defines sessions and events tables of its own. Never point its schema initialization at the aegis namespace.
- AEGIS owns authorization, tenant scope, A2A tasks, deadlines, evidence and audit. Retain aegis.sessions as the task-to-session mapping. Derive app_name from zone and role and user_id from a trusted tenant-scoped principal. Use the stored opaque adk_session ID. Only trusted services may resolve this tuple.
- ADK owns the session history and persisted state. Do not dual-write the same history into aegis.session_events or aegis.memory. Their key and expiry controls do not protect ADK tables. Validate state keys and redact content before persistence. Do not use shared app or user state for case data.
- Commit the mapping first. If the process stops before ADK creation, retry the same identity under a task lease. Reconcile concurrent creates. If a previously active session is missing, pause for review. Never silently replace lost history. Enforce expiry before reads and run a retention-aware cleanup process for both stores.
- Prove isolation across roles and tenants, restart recovery, orphan cleanup and redaction using synthetic data. If required controls cannot be enforced or atomic task and event commits are mandatory, retain the custom adapter.

## ADK session lifecycle

Use a custom BaseSessionService adapter for Python ADK 2.17.1. The built-in DatabaseSessionService manages an ADK schema. A database URL alone does not map it to the AEGIS tables. This adapter is planned in [issue #1](https://github.com/himanshu231204/AEGIS/issues/1).

| ADK identifier | Trusted mapping |
| --- | --- |
| app_name | Deployment zone and receiving role, for example aegis_ops_B1 |
| user_id | Opaque principal derived from tenant and authenticated task initiator |
| session_id | Random sessions.adk_session, resolved under tenant, receiver and assigned task |
| invocation_id | One execution within the session. Several events can share this ID |

1. Authenticate the A2A job and resolve the current revision. In a transaction set tenant context locally, lock the task and verify receiver, status and grant. Create one session on first use. For a duplicate delivery return the existing task outcome or resume permitted work. A concurrent writer must not start a second run.
2. Inject the adapter into the ADK Runner. Implement create_session, get_session, list_sessions and delete_session with server-side scoping. Reject cross-role access and expired sessions. Restrict deletion by retention and legal holds. Do not use ADK user: or app: state for case data.
3. For append_event and append_events, stage sanitized durable event and value objects. Lock the session, verify its expected position and atomically append ordered event pointers and upsert allowed state references. Commit before acknowledging progress. Remove temp: entries before storage. Never archive raw prompts or secrets. Support flush semantics if writes are buffered.
4. On restart, resolve the same session for the same active task. Load allowed, unexpired values and the ordered event history. Preserve ADK event IDs and tool-call correlation when rebuilding history. Reconcile pending receipts before resuming. Session restoration does not resume a Python call stack or authorize replaying tools.
5. A child task starts a separate session. C0 passes a scoped A2A artifact to B0, which sends an evidence slice to B1. B1 can store signin_refs and session_refs. Its response returns through A2A. No peer reads B1's session. A new case revision gets new tasks and sessions.

**Implementation gaps.** event_ref and value_ref are pointers. Provide a durable tenant-scoped object store and a versioned serialization format before claiming recovery. Add a stable per-session ADK event ID uniqueness constraint or equivalent deduplication ledger before retrying appends. Sequence uniqueness alone cannot prevent the same event at a new position. Test crashes between object staging and commit, missing objects, stale workers, tenant switching and expiry. Hold incomplete cases for review.

See [ADK sessions](https://adk.dev/sessions/session/) and [state scopes](https://adk.dev/sessions/state/).

## Storage contracts

| Concern | Write discipline |
| --- | --- |
| A2A | Persist local task and outbound job together. Use stable job_key per authenticated initiator, revision and receiver. Compare request_digest on conflict. Store remote_id and context_id scoped to endpoint_key. On task changes update status and append task_history atomically. Validate transitions, terminal state, deadlines, sender and replay at the service boundary. |
| Session memory | Implement an ADK SessionService adapter over sessions and ordered session_events. These are AEGIS tables, not an upstream ADK-managed schema. Keep only approved key references in memory. Bind each read to tenant, agent, task, session and unexpired timestamps. Never persist temp: state. Only publish reviewed knowledge versions. |
| Isolation | All scoped keys include tenant_id. Foreign keys enforce same-tenant references. Without a transaction-local tenant context the row policies return no rows for ordinary roles. The trusted API sets the context after authentication. Anyone with arbitrary SQL can change a custom setting, so never give agents raw database access. |
| Tool use | tool_grants defines allowed calls. tool_calls also records denied attempts, including unknown tools. Enforce grants, session ownership and resource scope in the gateway. |
| Service permissions | Give the intake service inventory and event writes, the dispatcher task writes, the session adapter memory writes, the policy service authorization writes and the executor action writes. Verifiers append observations. No runtime role owns tables, bypasses RLS or has DDL or TRUNCATE. No runtime grants are created by these migrations. |
| Queue | Claim available unsent rows with FOR UPDATE SKIP LOCKED and an expired or absent lease. Persist lease and attempts before delivery. Mark sent only after acknowledgment. Bound attempts and park exhausted jobs. A crash can cause redelivery. |
| Evidence and privacy | References identify objects in an authorized encrypted store. Never store secrets or raw logs in keys, messages or audit metadata. Keep retention and legal-hold decisions outside agent control. Expiry does not delete data. Schedule purges and retain held dependencies. |
| Audit and recovery | Stream audit rows to an independent protected sink. Use separate point-in-time recovery and restore drills per zone. Resume read-only and reconcile in-flight changes before enabling writes. |

## Enforcement limits

DDL rejects wrong-zone agent codes, cross-tenant links, invalid delegation edges, mismatched session receivers, unknown memory keys, self-approval and invalid reviewed authorizations. A proposal update requires a new row. A new policy decision after a denial requires explicit review by the service.

Before executing, lock the work row and recheck the current revision, latest applicable decision, approver role, policy version, authorization lifetime, live target, emergency stop and audit availability. Do not trust a stored authorization alone. The application also enforces role-specific actions, evidence freshness, artifact schemas, lab sanitization, case-to-verification scope and immutable completion history. Tenant policies alone cannot enforce these rules.

## Deployment and tests

From the repository root, run the following only against **two new disposable databases**. Set OPS_TEST_URL and LAB_TEST_URL to separate administrator connections. These are one-time baselines. Do not run both zone migrations in one database. Use a migration ledger for subsequent versions.

```bash
set -eu
for zone in operations lab; do
  if [ "$zone" = operations ]; then url="$OPS_TEST_URL"; else url="$LAB_TEST_URL"; fi
  psql -X -v ON_ERROR_STOP=1 "$url" \
    -f db/001_common.sql -f "db/002_$zone.sql" \
    -c "SET aegis.tenant_id='00000000-0000-0000-0000-000000000001'" \
    -c "INSERT INTO aegis.tenants(id,name) VALUES(current_setting('aegis.tenant_id')::uuid,'sandbox')" \
    -f "db/seed_$zone.sql" -f db/test_integrity.sql -f db/test_rls.sql
done
```

Tests raise an error on unexpected acceptance and roll back test data. The migrations and example tenant remain. The RLS test temporarily creates a restricted role. For real onboarding, set the authenticated tenant ID with SET LOCAL in an explicit transaction, insert the tenant and run the appropriate seed once. Use a dedicated provisioning identity. Keep the SQL seeds synchronized with the [registry](agent-registry.json).

Before live use, exercise concurrent revision changes, duplicate delivery, pooled connections, restore procedures and the ADK adapter with the pinned SDK. Those scenarios require the runtime.
