# PostgreSQL persistence design

[Entity diagrams](erd.md) · [DDL and tests](../db/) · [ADK roles](low-level-design.md) · [A2A profile](a2a.md)

**Baseline 1 · PostgreSQL 17.** Two independent databases share a migration, never a connection or foreign key. Use separate deployments, network boundaries, encryption keys, backups and credentials. The operations side owns real tenant IDs. Lab tenants use independent synthetic identities.

Dependabot proposes PostgreSQL 17 minor releases only. A major upgrade is a planned change: PostgreSQL 18 and later images store data under `/var/lib/postgresql/MAJOR/docker`, so the volume mounts in `compose.yaml` must move to `/var/lib/postgresql`, and existing data needs `pg_upgrade` or a dump and restore. Update the CI and guide image tags and run the full integration suite in the same change.

| Install | Tables | Agent registry |
| --- | --- | --- |
| [Common](../db/001_common.sql) + [operations](../db/002_operations.sql) | 20 shared definitions + 19 operations tables | C0, B0–B5, P0–P5 |
| [Common](../db/001_common.sql) + [lab](../db/002_lab.sql) | 20 shared definitions + 6 lab tables | R0–R3 |

## Querying managed cases

The operations case service uses SQLAlchemy Core to compose its case-list query. The Psycopg dialect produces SQL and bound parameters for the cursor already held by the policy transaction. The permission check and read therefore share one connection, tenant setting and transaction deadline. See the [case service](case-service.md#run-the-service) for the filters and result shape.

The numbered SQL migrations in [db](../db/) own table definitions, row-level policies and indexes. The case-list query only describes the columns it reads.

## Walk one case through storage

1. A tenant enrolls a source and asset. A coverage row represents the expected pair even before the first event. Compare heartbeat and expected interval to identify stale sources.
2. In one transaction ingest the provider event, evidence metadata and outbox job. Deduplicate by tenant, source and external key. Reuse an identical event on retry and quarantine conflicting content. Findings track a particular build. Join tables allow one finding to participate in multiple cases.
3. Create a work row and its cases extension together. Lock the work row before assigning the next revision. Link the evidence set to that revision. A materially different scope, evidence set or plan creates a new revision. The highest committed version is current. Batch evidence under the [revision rules](case-service.md#when-to-create-a-revision).
4. C0 receives a root task on that revision. Each child references a parent with the same revision and the caller must match the parent receiver. A route authorizes the pair. Each receiver can create one private session per task. Messages, status history and artifacts remain distinct from ADK events.
5. A proposal references the originating task, revision, policy, asset, normalized parameter digest, recovery procedure and expiry. An independent reviewer records a decision. Only the policy service issues authorizations. An authorization can have one action. Reconcile retries by idempotency key. A rollback is a separately authorized action referencing the original.
6. The verifier records fresh observations and evidence. Retain pending and failed attempts. Use a new task for each new verification. Only the case service can close after confirming scope, actual build and health. An incident closing does not resolve its linked findings.
7. A reviewed export crosses the transfer broker under a random opaque token. Lab suites contain synthetic fixtures. Each run has its own work scope. One trace per run and fixture supports independent scores and a single verdict. Only sanitized metrics return through the broker. The token is a correlation value, never a credential.

## Built-in ADK persistence

**Selected baseline for [issue #1](https://github.com/himanshu231204/mutex-ai/issues/1).** Use Python ADK 2.17.1 DatabaseSessionService with PostgreSQL. The existing mutex-ai migrations remain unchanged.

- Give each zone an isolated ADK database and credentials. Keep the mutex-ai database separate. ADK defines sessions and events tables of its own. Never point its schema initialization at the mutex_ai namespace.
- mutex-ai owns authorization, tenant scope, A2A tasks, deadlines, evidence and audit. Retain mutex_ai.sessions as the task-to-session mapping. Derive app_name from zone and role and user_id from a trusted tenant-scoped principal. Use the stored opaque adk_session ID. Only trusted services may resolve this tuple.
- ADK owns the session history and persisted state. Do not dual-write the same history into mutex_ai.session_events or mutex_ai.memory. Their key and expiry controls do not protect ADK tables. Validate state keys and redact content before persistence. Do not use shared app or user state for case data.
- Commit the mapping first. If the process stops before ADK creation, retry the same identity under a task lease. Reconcile concurrent creates. If a previously active session is missing, pause for review. Never silently replace lost history. Enforce expiry before reads and run a retention-aware cleanup process for both stores.
- Prove isolation across roles and tenants, restart recovery, orphan cleanup and redaction using synthetic data. If required controls cannot be enforced or atomic task and event commits are mandatory, document the gap and evaluate an ADK extension.

## ADK session lifecycle

The trusted application resolves these identifiers before calling the ADK Runner.

| ADK identifier | Trusted mapping |
| --- | --- |
| app_name | Deployment zone and receiving role, for example b1_identity_analyst. Zones use separate databases |
| user_id | Opaque principal derived from tenant and authenticated task initiator |
| session_id | Random sessions.adk_session, resolved under tenant, receiver and assigned task |
| invocation_id | One execution within the session. Several events can share this ID |

The receiving service authenticates the A2A job, checks task ownership and resolves its private session. The ADK Runner uses DatabaseSessionService to persist session events and state. A child task gets its own session. Transfer only scoped artifacts between roles. On restart, reconcile task status and pending receipts before resuming. Recovering history does not resume the Python call stack.

See [ADK sessions](https://adk.dev/sessions/session/) and [state scopes](https://adk.dev/sessions/state/).

## Storage contracts

| Concern | Write discipline |
| --- | --- |
| A2A | Persist local task and outbound job together. Use stable job_key per authenticated initiator, revision and receiver. Compare request_digest on conflict. Store remote_id and context_id scoped to endpoint_key. On task changes update status and append task_history atomically. Validate transitions, terminal state, deadlines, sender and replay at the service boundary. |
| Session memory | Use DatabaseSessionService for ADK state and events. Keep only approved key references in memory. Bind each read to tenant, agent, task, session and unexpired timestamps. Never persist temp: state. Only publish reviewed knowledge versions. |
| Isolation | All scoped keys include tenant_id. Foreign keys enforce same-tenant references. Without a transaction-local tenant context the row policies return no rows for ordinary roles. The trusted API sets the context after authentication. Anyone with arbitrary SQL can change a custom setting, so never give agents raw database access. |
| Tool use | tool_grants defines allowed calls. tool_calls also records denied attempts, including unknown tools. Enforce grants, session ownership and resource scope in the gateway. |
| Service permissions | Give the intake service inventory and event writes, the dispatcher task writes, the ADK runtime scoped access to its own store, the policy service authorization writes and the executor action writes. Verifiers append observations. No runtime role owns tables, bypasses RLS or has DDL or TRUNCATE. No runtime grants are created by these migrations. |
| Queue | Claim available unsent rows with FOR UPDATE SKIP LOCKED and an expired or absent lease. Persist lease and attempts before delivery. Mark sent only after acknowledgment. Bound attempts and park exhausted jobs. A crash can cause redelivery. |
| Evidence and privacy | References identify objects in an authorized encrypted store. Never store secrets or raw logs in keys, messages or audit metadata. Keep retention and legal-hold decisions outside agent control. Expiry does not delete data. Schedule purges and retain held dependencies. |
| Audit and recovery | Stream audit rows to an independent protected sink. Use separate point-in-time recovery and restore drills per zone. Resume read-only and reconcile in-flight changes before enabling writes. |

## Enforcement limits

DDL rejects wrong-zone agent codes, cross-tenant links, invalid delegation edges, mismatched session receivers, unknown memory keys, self-approval and invalid reviewed authorizations. A proposal update requires a new row. A new policy decision after a denial requires explicit review by the service.

Before executing, lock the work row and recheck the current revision, latest applicable decision, approver role, policy version, authorization lifetime, live target, emergency stop and audit availability. Do not trust a stored authorization alone. The application also enforces role-specific actions, evidence freshness, artifact schemas, lab sanitization, case-to-verification scope and immutable completion history. Tenant policies alone cannot enforce these rules.

## Deployment and tests

Start a new development workspace with [make dev](development.md). The ledger applies 001–005, plus 006 in operations, and records checksums in each database. The commands below exercise the original baseline directly in separate throwaway databases. Do not mix them with the ledger-managed databases.

From the repository root, run the following only against **two new disposable databases**. Set OPS_TEST_URL and LAB_TEST_URL to separate administrator connections. These are one-time baselines. Do not run both zone migrations in one database. Use a migration ledger for subsequent versions.

```bash
set -eu
for zone in operations lab; do
  if [ "$zone" = operations ]; then url="$OPS_TEST_URL"; else url="$LAB_TEST_URL"; fi
  psql -X -v ON_ERROR_STOP=1 "$url" \
    -f db/001_common.sql -f "db/002_$zone.sql" \
    -c "SET mutex_ai.tenant_id='00000000-0000-0000-0000-000000000001'" \
    -c "INSERT INTO mutex_ai.tenants(id,name) VALUES(current_setting('mutex_ai.tenant_id')::uuid,'sandbox')" \
    -f "db/seed_$zone.sql" -f db/test_integrity.sql -f db/test_rls.sql
done
```

Tests raise an error on unexpected acceptance and roll back test data. The migrations and example tenant remain. The RLS test temporarily creates a restricted role. For real onboarding, set the authenticated tenant ID with SET LOCAL in an explicit transaction, insert the tenant and run the appropriate seed once. Use a dedicated provisioning identity. Keep the SQL seeds synchronized with the [registry](agent-registry.json).

Before live use, exercise concurrent revision changes, duplicate delivery, pooled connections, restore procedures and the ADK session service with the pinned SDK. Those scenarios require the runtime.
