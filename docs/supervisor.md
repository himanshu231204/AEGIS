# Distributed execution supervisor

[Service](../mutex_ai/supervisor.py) · [Migration](../db/004_supervisor.sql) · [Tests](../tests/integration/test_supervisor.py) · [Policy](policy.md)

Each worker process polls the same PostgreSQL primary for its tenant and zone. Operations and lab have separate databases. The registry defines all 17 eligible roles. Start workers only for the roles their authenticated service accounts may handle.

## Enable a tenant

1. Drain existing direct runners and apply migrations 001 through 005 in order, selecting the right 002 profile. Operations also needs 006 and 007 for the [case service](case-service.md). Upgrade all policy clients before admitting new work. Migration 004 is required even for direct runners.
2. Assign the [policy service privileges](policy.md) to the trusted service. For scheduling, also grant SELECT, INSERT and UPDATE on execution_queue and execution_effects, UPDATE(tool_token) on execution_grants and UPDATE(tenant_id) on scheduler_limits for row locking. Keep limit configuration with the operator. Use a non-owner role without BYPASSRLS. Do not expose SQL, lease keys, grants or service identities to models.
3. Under the operator's tenant context, insert one row in mutex_ai.scheduler_limits with the tenant_id. This activates mandatory lease checks for the tenant. Without this row the supervisor refuses work and direct policy bindings retain their previous behavior. Never delete the row to bypass a stop.
4. Assign scheduler.submit to admission, scheduler.cancel to cancellation operators and scheduler.recover to scheduled recovery. Workers need worker:ROLE for each role they poll. The task initiator still needs invoke:ROLE. Derive principals from trusted authentication.
5. Create the task and session and issue its policy grant. Retry admission with the same task ID if delivery is uncertain. Reuse the original job key and verify the request digest. An enqueue returning False indicates duplicate or inactive work.

| Setting | Default | Scope |
| --- | ---: | --- |
| tenant_slots | 16 | All leases for the tenant |
| worker_slots | 4 | All processes sharing a worker principal |
| role_slots | 4 | Each receiver |
| sibling_slots | 4 | Direct children of one parent |
| lease_seconds | 15 | Capped by task, session and grant expiry |
| max_attempts | 3 | Includes initial claim. Keep Limits.runs at least this high |

### Slots reserved for children

A coordinator holds its slot while it waits, so coordinators could otherwise fill every slot and block the children they wait for. A claim must leave room for the longest delegation chain below its role:

| Role | Slots that must stay free |
| --- | ---: |
| C0 | 2 |
| B0, P0, R0 | 1 |
| Specialists | 0 |

With 16 tenant slots, C0 tasks can use at most 14. The rule also applies to worker_slots, counting only roles that the worker principal may claim. A principal limited to C0 can use all its slots. A principal shared by every operations role runs at most two C0 tasks with the default of four.

Admission raises an error if tenant_slots cannot hold a role's chain. The minimum is three for C0. Worker limits are not checked at admission: a principal shared across a full C0 chain needs at least three slots, or it never claims C0. role_slots and sibling_slots have no reservation.

Claims use the policy transaction's tenant advisory lock and PostgreSQL time. The highest eligible priority from 9 to 0 wins, then oldest queue time and task ID. A retry moves to the back of its priority. Limit changes affect future claims. Keep coordinators active until children finish. Run workers for every role a coordinator can call. Load-test lock contention and long waits at lower priorities.

## Worker integration

The host supplies authenticated IDs, a policy pool, a trusted role builder and an async executor. Run admission and worker loops in their respective services.

```python
import asyncio
from mutex_ai.supervisor import Supervisor

admission = Supervisor(policy, submitter_id)
accepted = await asyncio.to_thread(admission.enqueue, task_id, priority=3)

worker = Supervisor(policy, worker_id)
stop = asyncio.Event()
handler = worker.adk_handler(build_role, execute)
await worker.serve(["B1"], handler, stop, slots=2)
```

The adapter builds a fresh guarded ADK App per claim. Implement execute(app, lease, authority) using the trusted session and input mapped to lease.task, the factory's guarded_runner and PolicyPorts bound to the same authority. Close the runner in a finally block. Return an opaque result reference after successful validation. Exceptions fail the attempt terminally. Setting stop drains active work. Cancel the serving coroutine to stop local handlers and let abandoned leases expire.

## Failure handling

- Claim creates a random lease key and increments the attempt number (fence). Policy decisions, heartbeats, effect reservations, receipts and completion require current ownership. Only one result can commit. Never publish intermediate work as final. Scope staged artifacts by task and fence.
- The loop renews at one-second intervals under normal conditions. A failed heartbeat stops the local async handler. Database outages prevent new authorizations. Do not block the event loop or suppress cancellation.
- Call cancel(task_id) on an authorized supervisor to cancel the task and its nonterminal descendants atomically. Repeated cancellation returns zero. Emergency policy stops also invalidate authority. Already transmitted requests and blocking threads may continue. Use independent transport deadlines and [remote A2A cancellation](distributed-execution.md).
- Claims automatically recover up to 64 expired or revoked entries per pass. Run sweep() periodically for idle queues. Expired leases can be reclaimed while grants and attempts remain. Inspect supervisor audit reasons including lease_expired, attempts_exhausted and reconcile_effect.
- For internal MCP writes use [transactional publication](distributed-execution.md) exclusively. Do not call reserve or receipt separately for these writes.
- Before any external effect the trusted adapter must obtain policy approval and call reserve(lease, stable_effect_key). Never execute on False. Forward a stable tenant/task/effect idempotency key and the current fence to the provider. Record confirmation with receipt(lease, stable_effect_key, receipt_ref). Offload synchronous calls with asyncio.to_thread. Missing receipts block automatic replay. Review unresolved reservations even on canceled tasks against the provider ledger. Never infer success from a reservation.
- Duplicate protection covers queue admission, lease ownership, result commits and explicitly reserved effects. A lost worker may still be computing. Exactly-once external effects require cooperation from the destination.

Run the [integration suite](policy.md#reproduce) with Python 3.11+ and a disposable PostgreSQL cluster. It includes competing claims, abrupt process exit, stale authorization, cancellation, recovery limits and an offline ADK worker loop. Production providers and multi-host failover require separate qualification.
