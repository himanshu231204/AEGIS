# Distributed cancellation and effect publication

[Protocol](a2a.md) · [HTTP client and server](../mutex_ai/cancellation.py) · [MCP adapter](../mutex_ai/effects.py) · [Tests](../tests/integration/test_distributed.py)

## Rollout

Drain old workers and gateways. Apply [005_effects.sql](../db/005_effects.sql) after 004 in both databases. Provision [supervision](supervisor.md) per tenant. Keep separate issuers, pools, credentials and networks for operations and lab.

In addition to the policy permissions, the scheduler needs UPDATE(tool_token) on execution_grants. The trusted transactional service needs SELECT and INSERT on effect_results and INSERT on artifacts, plus INSERT on exports in operations or traces in lab for the applicable writer. Keep these grants off agent identities. All attempts for a tenant must use a single fenced PostgreSQL primary. A replica with stale lease state cannot authorize effects. Drain before rollback and retain the ledger.

## Cancel a remote task

Use the [A2A 1.0 HTTP+JSON binding](https://a2a-protocol.org/v1.0.0/specification/). Mount cancellation_app(supervisor, endpoint, gateway, verified_peer) at the registered HTTPS base of each receiving service. The supervisor principal needs scheduler.cancel. Configure a separate Endpoint(role, key, card_digest, url) from the reviewed directory. Persist remote_id, context_id, endpoint_key and card_digest at admission. Require mTLS and obtain verified_peer(request) from authenticated connection state. Never trust a caller-supplied identity header.

The issuer authenticates the initiating principal and delegation before signing a short-lived RS256 JWT for audience mutex_ai:ZONE:cancel. Match the original task's agent_token as jti, caller as sub, scope cancel:ROLE and the exact tenant, zone, scopeRef, revision and jobId. Only the original calling service can use the endpoint. The cancellation credential is independent of the MCP bearer, so a stop remains possible when execution is blocked.

```python
from mutex_ai.cancellation import CancelClient

client = CancelClient(endpoint, ca=trust_bundle, cert=client_cert, key=client_key)
task = await client.cancel(remote_id, context_id, cancellation_token, timeout=5)
canceled = task["status"]["state"] == "TASK_STATE_CANCELED"
```

POST /tasks/{id}:cancel checks the A2A-Version header, peer, signed claims, registry edge, card and saved task mapping. Cancellation and finalization share the supervisor lock. The winner determines the outcome. Descendants in the zone database lose authorization in the same transaction. A running handler detects cancellation on heartbeat. A separate peer database requires a separate CancelTask request from its authorized caller.

The client retries transient failures twice within the timeout. GET /tasks/{id} reconciles a terminal cancellation rejection, including a lost success response. Treat timeout or failure as unknown. Reconcile before reporting success. The adapter implements these two operations and does not provide SendMessage or a general A2A server.

## Commit under the current lease

Use the same logical effect key after retries, including takeover. Derive it from trusted durable workflow state. A model, transport retry or lease number must never choose a new ID. Issue fresh MCP credentials after takeover. The issuer must verify current lease ownership before releasing the rotated credential.

```python
from mutex_ai.effects import TransactionalPorts, publish_prepared
from mutex_ai.contracts.gateway import Gateway

# At the authenticated MCP service, bind the peer to its worker principal.
grant = verifier.authenticate(token, "mcp")
ports = TransactionalPorts.downstream(worker, grant, stable_key, read_handler,
                                      writers=prepared_writers)
gateway = Gateway(zone, issuer, public_key, ports)
result = await gateway.call(token, tool_name, args)
```

The downstream lookup uses the worker identity and current tool token. The transaction rechecks owner, key, fence, expiry, policy, grant, resource references and tool permissions. It debits budget only for a new effect, validates output, records the receipt and checks the lease again before returning. A matching replay returns the stored output. A different operation or request digest under the same key conflicts. An unresolved older reservation also conflicts. Check isError in MCP results. Never retry a conflict with a new key.

| Tool | Atomic PostgreSQL change |
| --- | --- |
| case.route | Append a checkpoint artifact using a preauthorized checkpoint reference as key |
| fixture.redact | Register a trusted synthetic artifact reference |
| fixture.stage | Create an unreleased export for a synthetic artifact belonging to the task |
| mock.run | Register a trace matching the approved fixture, run and seed |

For the last three, bind prepared_writers[name] = publish_prepared(name, task_id, validated_input, staged_output) in trusted code. Compute results in quarantine or disposable lab storage and verify provenance first. Missing writers fail closed. Existing registry permissions still apply to all 17 roles. No new tool grants or production actions are added.

Exactly-once means one committed database publication per tenant, task and stable key. Keep receipts for the entire replay window. A failed transaction leaves no publication. A crash after commit can lose the reply, and the next authorized attempt reads the receipt. Preparation may run again. External APIs, file writes and other databases are outside this transaction. Use destination-enforced fencing and idempotency plus reconciliation for them. Do not perform network calls inside a writer.

## Failover test

Install the runtime dependencies and OpenSSL CLI. Run the [disposable database suite](policy.md#reproduce). The default test starts a second Python process on the same machine, exits it immediately after commit, waits for lease expiry, reclaims on attempt two and verifies exactly one checkpoint and receipt. The HTTPS test creates temporary certificates and cancels a live handler on loopback.

To run the same takeover test across two machines, use two isolated test hosts with distinct hostnames, identical checkouts and a shared disposable PostgreSQL primary. Configure MUTEX_AI_TEST_ADMIN_DSN independently on both hosts with access to the temporary test databases and roles. Never use production credentials. On host B expose a test-only command named mutex-ai-failover-worker on the SSH user's PATH that runs python -m tests.support.failover_worker from the checkout with its virtual environment. Use a pinned known_hosts entry on host A and an authorized noninteractive SSH alias. Run on host A from the project root.

```bash
MUTEX_AI_FAILOVER_SSH=worker-b python -m unittest tests.integration.test_distributed -k host_loss_after_commit -v
```

Check that the test ran without skips. With the alias set, SSH failure or a matching hostname fails the test. The harness passes only database name, tenant and worker IDs over stdin. This exercises worker loss across hosts with a surviving primary. PostgreSQL primary promotion and network partitions need separate qualification.
