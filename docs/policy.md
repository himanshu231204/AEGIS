# Central authorization for mutex-ai

[Service](../mutex_ai/policy.py) · [PostgreSQL migration](../db/003_policy.sql) · [Tests](../tests/integration/test_policy.py) · [Safety hooks](agent-safety.md)

This is an internal Python service shared by ADK and the A2A/MCP gateway. PostgreSQL is the central decision store for all workers within one deployment. There is no unauthenticated admin HTTP endpoint. Run operations and lab in independent databases with different credentials.

## Integration

1. Apply 001_common, the appropriate 002 migration, 003_policy, 004_supervisor and 005_effects once per database. Apply 006_cases and 007_case_list in operations only. Seed the matching registry per tenant. Install mutex_ai/requirements.txt. Keep the migration owner separate.
2. Assign trusted principals to roles via memberships. The task initiator needs invoke:ROLE for the receiver, for example invoke:B1. The protected admission service resolves the authenticated operator identity with policy.issue. Emergency operators require policy.stop, and recovery operators require policy.resume. Do not accept an actor UUID from request data. Do not give agents these administrative permissions or SQL credentials.
3. Register work, revision, task and session mapping before execution. Active work states are open, active, investigating, review and verifying. Tasks must be submitted or working. The ADK user ID must match the opaque initiator subject. Keep parent tasks active during delegation. The registry and database tool grants form the maximum role permissions.
4. Resolve allowed object IDs from trusted evidence membership, including approved output references, cursor IDs and the scope reference. Validate time windows and record contents at the source gateway. Child grants must be a subset of parent resources. References are exact matches, never wildcards. Scope generated object IDs before use. The service cannot infer ownership from arbitrary text.
5. For supervised tenants, use the [worker adapter](supervisor.md). The direct binding example below is for tenants without scheduler limits. Bind one authority per admitted task. Pass it into the guarded factory and the gateway. The trusted builder and executor come from the deployment. No model receives a grant or signing key.

```python
from mutex_ai.policy import Policy, PolicyPorts, Limits
from mutex_ai.factory import create
from mutex_ai.contracts.gateway import Gateway

policy = Policy(pool, "operations", tenant_id)
grant = policy.issue(
    administrator_id, task_id, ["asset.read", "identity.read"],
    approved_resource_ids, Limits(),
    Limits(runs=16, models=32, attempts=48, tools=48, dispatches=16),
    ttl=60,
)
if grant is None:
    raise PermissionError("Admission denied")
authority = policy.bind(task_id, grant["id"])
app = await create("B1", zone="operations", authority=authority, builder=build_role)
gateway = Gateway("operations", issuer, public_key, PolicyPorts(authority, execute))
```

Issue and stop are synchronous. Call them in a worker when running from an async service. The ADK callbacks and async gateway paths offload database calls. The sync tools/list path needs a worker. Use a dedicated psycopg_pool.ConnectionPool with finite size, short connection timeouts and default READ COMMITTED isolation. Never share the bound App across tasks.

Use the approved JWT issuer with the existing [audience and sender rules](api.md). Use [TransactionalPorts](distributed-execution.md) for write tools. PolicyPorts denies writes. On reclaim, reissue the MCP credential using the rotated tool_token. Set the invocation jti to agent_token and the tool jti to tool_token, both serialized as UUID strings. These are identifiers, never bearer credentials. The token tenant is the tenant UUID, scopeRef is work.reference, jobId is tasks.job_key and revision is revisions.version. Limit JWT scopes to granted operations. Signatures, expiry and request structure are checked by Gateway before the policy adapter. Enforce peer authentication and token binding at ingress.

## Budget and revocation semantics

Each authority check revalidates membership, pinned revision, session, task, expiry, ancestor grants and emergency status. The first grant sets the shared revision ceiling. Later grants cannot refill it. The default task limit allows three runs, matching the supervisor's three attempts. Size the shared ceiling for every planned task times its allowed attempts, or a late task can run out of budget. The transaction debits both task and revision balances or neither. Audit failure rolls back both. A tenant advisory lock serializes these short decisions across workers. Set capacity after load testing. Database errors must fail closed.

A task stays on the revision it was created for. After a newer revision is committed:

| Work on the older revision | Result |
| --- | --- |
| Root task already working, including its retries | Continues until its deadline or grant expiry |
| Child of a live parent | Can be admitted and finish |
| Root task queued but not started | Refused, and canceled by the supervisor |
| Root task not queued yet | Enqueue refuses it and leaves it submitted. The caller must cancel it or admit in one transaction, as the [case service](case-service.md#transactions) does |
| Write tools other than case.route | Refused with audit reason superseded |
| Authorization for its proposal | Rejected by the database |

A new revision alone therefore does not stop running work. Call policy.stop when scope is withdrawn or evidence is invalid. The [case service](case-service.md) owns that decision.

| Counter | Charged at |
| --- | --- |
| runs | ADK before-run authorization |
| models | Model request authorization |
| attempts | ADK tool request authorization |
| tools | MCP gateway execution admission |
| dispatches | A2A invocation admission |

Result validation does not charge a second time. A reserved call still counts if the provider fails. This is a call budget. Token cost, concurrent worker leases and exactly-once external side effects require separate accounting. Do not replay writes based solely on a positive decision.

- Stop one task with policy.stop(actor, task=task_id), a role with policy.stop(actor, role="B1"), or the entire tenant with policy.stop(actor). Descendants recheck their ancestors. Use resume=True with the same selector to clear the stop. Existing revoked grants stay invalid. Issue a new task for recovery.
- For a database-wide emergency, a designated DB operator runs `UPDATE mutex_ai.deployment_switch SET paused=true`. Setting paused=false allows new grants. Every update advances the epoch and records the operator in deployment_history. Apply separately in each zone for a system-wide pause.
- A committed stop blocks subsequent decisions. It cannot interrupt already running calls. Send A2A cancellation, reconcile receipts and fence stale completions independently. A grant is unique per task and expires at the earliest of the TTL (1–300 seconds), task deadline or session expiry.

## Least privilege and auditing

Use a trusted non-owner, non-BYPASSRLS database identity. Grant schema usage and SELECT only on principals, roles, memberships, tasks, agents, work, revisions, sessions, tool_grants, policy_stops, execution_grants, execution_budgets, scheduler_limits, execution_queue and deployment_switch. For locking, grant UPDATE on tasks(status), sessions(expires_at), work(state) and deployment_switch(singleton). Never grant the service UPDATE on paused or epoch. Grant INSERT on audit, policy_stops, execution_grants and execution_budgets, DELETE on policy_stops, UPDATE on execution_grants(remaining, revoked_at) and execution_budgets(remaining). Keep arbitrary SQL outside this trusted service.

Policy decisions and plugin observations are separate audit records. Count policy.* records for budget decisions and hook.* for plugin outcomes. No raw evidence, credentials or tool payloads enter these records. Gateway rejections before policy evaluation and absent task mappings require ingress audit. Protect logs using a separate retention and export policy. Tenant settings are assigned by trusted code.

## Reproduce

Use a disposable PostgreSQL cluster with a test administrator able to create roles and databases. Never point this suite at production. Set MUTEX_AI_TEST_ADMIN_DSN in the test environment. Without it the integration tests skip.

```bash
python -m unittest discover -s tests -t . -p "test_*.py" -v
python -m unittest mutex_ai.contracts.test_contracts -v
```

The suite creates and drops temporary databases and roles. It checks the seeded operations and lab profiles using restricted worker connections, real transactions and concurrent clients. Its MCP provider is a local double. No live provider, external identity system or production data is required.
