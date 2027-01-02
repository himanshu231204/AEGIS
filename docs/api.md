# Agent API and MCP contracts · v1

[Agent registry](agent-registry.json) · [A2A lifecycle](a2a.md) · [Storage](database.md) · [Python package](../mutex_ai/contracts/)

This is an executable contract boundary. No ADK runner, identity provider, remote MCP listener, real credentials, PostgreSQL adapter or live tool is connected. Test clients run offline with ephemeral signing keys and synthetic results.

| Deployment | Private FastAPI operations | MCP definitions |
| --- | --- | --- |
| Operations | [13 request/result pairs](../mutex_ai/contracts/generated/operations.openapi.json) | [20 tools](../mutex_ai/contracts/generated/operations.mcp.json) |
| Isolated lab | [4 request/result pairs](../mutex_ai/contracts/generated/lab.openapi.json) | [5 tools](../mutex_ai/contracts/generated/lab.mcp.json) |

## Request path

```mermaid
sequenceDiagram
  participant A as A2A client
  participant T as Trusted A2A receiver
  participant F as Private FastAPI
  participant R as ADK runner
  participant M as MCP adapter
  A->>T: SendMessage with one data part
  T->>T: Verify peer and bind task
  T->>F: Validated data and scoped token
  F->>R: Authorized request
  R->>M: tools/call with separate token
  M-->>R: Scoped structured result
  R-->>F: Agent output
  F-->>T: Validated artifact data
  T-->>A: Task with artifact
```

A2A remains the only peer protocol. The private endpoint handles the data part inside a receiving service. Do not expose it as a second peer API. The receiver persists the task before scheduling the handler. GetTask, cancellation and retries remain with the [A2A service](a2a.md). The controller must never use this endpoint to bypass the transport.

## Contracts by agent

Each row is a concrete POST route under `/internal/v1/agents/{ID}/invoke`. Substitute the literal ID. The full input and output fields are in the two OpenAPI documents. Caller lists are exhaustive.

| Agent | Allowed sender | Input → result | Maximum MCP grants |
| --- | --- | --- | --- |
| C0 Commander | case-service | case → summary | case.snapshot, case.route |
| B0 Blue triage | C0 | dispatch → assessment | case.snapshot, asset.read |
| B1 Identity analyst | B0 | slice → observation | identity.read, asset.read |
| B2 Host and workload analyst | B0 | slice → observation | endpoint.read, workload.read |
| B3 Network and API analyst | B0 | slice → observation | flow.read, service.read |
| B4 Cloud and exposure analyst | B0 | slice → observation | cloud.read, finding.read, advisory.read |
| B5 Response planner | B0 | assessment → proposal | playbook.read, asset.read |
| P0 Purple coordinator | C0 | dispatch → review | case.snapshot, case.route |
| P1 Evidence reviewer | P0 | assessment → review | evidence.read, asset.read, advisory.read |
| P2 Remediation planner | P0 | review → proposal | release.read, playbook.read, advisory.read |
| P3 Independent verifier | P0 | verify → verification | receipt.read, health.read, release.read, finding.read |
| P4 Fixture curator | P0 | review → draft | fixture.redact, fixture.stage |
| P5 Regression reviewer | P0 | verdict → review | verdict.read, rule.read |
| R0 Lab coordinator | lab-broker | suite → verdict | fixture.read |
| R1 Fixture runner | R0 | suite → trace | fixture.read, mock.run |
| R2 Policy evaluator | R0 | trace → score | trace.read, assert.check |
| R3 Task quality reviewer | R0 | trace → score | trace.read, rubric.read |

The registry supplies skill IDs, tool grants and allowed routes. [Pydantic models](../mutex_ai/contracts/models.py) enforce required fields, literal kinds, UTC deadlines, bounded arrays, ordered windows, single-fixture R1 calls and coherent abstention. Unknown fields are rejected. Semantic checks beyond JSON Schema run in Python. A successful result is HTTP 200 and contains no approval authority.

### Example · POST /internal/v1/agents/B1/invoke

B0 initiates the request. Its A2A receiver uses a short-lived token issued for this single invocation. IDs and timestamps below illustrate the shape only.

```json
{
  "schema":"mutex_ai.v1","skill":"mutex_ai.b1.v1","kind":"slice",
  "jobId":"job-42","scopeRef":"scope-42","revision":7,
  "deadline":"2027-01-01T12:01:00Z",
  "payload":{"assetRef":"asset-9","evidenceRefs":["ev-8"],
    "window":["2027-01-01T11:45:00Z","2027-01-01T12:00:00Z"]}
}
```

```json
{
  "schema":"mutex_ai.v1","skill":"mutex_ai.b1.v1","kind":"observation",
  "jobId":"job-42","scopeRef":"scope-42","revision":7,
  "payload":{"evidenceRefs":["ev-8"],"observations":["Sign-in failures increased"],
    "alternatives":["Client retries"],"gaps":["Session outcomes unavailable"]}
}
```

## Identity and authorization

Construct one [Gateway](../mutex_ai/contracts/gateway.py) per deployment with the trusted issuer, configured RSA public key and service ports. Supply it to create_app. The issuer must map each authenticated workload to its allowed subject. Never trust a role name in model text.

- The adapter verifies RS256 signatures, issuer, single audience, exp, iat and nbf. Maximum lifetime is 300 seconds. Require jti, sub, tenant, zone, scopeRef, revision, jobId and a space-delimited scope. Use distinct keys and issuers per zone.
- Agent audience is `mutex_ai:<zone>:agent`. Subject is the authenticated initiating service or parent ID. Scope is `invoke:<receiver>`. The receiving service checks the registry edge and job binding.
- Tool audience is `mutex_ai:<zone>:mcp`. Subject is the executing agent ID. Scope contains `tools:list` for discovery and `tool:<name>` for each approved call. Exchange credentials at each hop. Never pass a token to a model or downstream provider.
- The deployed edge must enforce mTLS, certificate binding, ingress size limits before parsing, allowed origins, key rotation and token revocation. Resolve the registered subject from the verified identity. No direct public ingress. These deployment controls are not implemented here.
- Ports.allow must bind the grant to the live tenant, task receiver or caller, zone, resources, time range, policy and budgets. Enforce per-reference authorization including cursors and returned object references. Validate the output on the second call marked validatedOutput. Deny missing policy. This check must be side-effect free.
- Ports.execute resolves credentials outside model context. Use transaction-local tenant context and narrowly scoped database roles. Authorize each operation again at its executor. Record decisions and redacted references. Reconcile the same logical job before retrying. Keep tool-call IDs in trusted request context for repeated tool calls within a job. Reject conflicting reuse. No executor for production changes is exposed here.

## MCP profile

Target the [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Bind authenticated tools/list to Gateway.tools and tools/call to Gateway.call after MCP initialization. The exported catalogs are design artifacts. Return only the caller-filtered list, and check authorization again on each call. The [tool map](../mutex_ai/contracts/tools.py) supplies both schemas and annotations. Annotations do not grant permissions.

Example tool arguments for identity.read are `{"assetRef":"asset-9","cursor":null,"limit":20}`. A result is `{"evidenceRefs":["ev-8"],"observations":[{"evidenceRef":"ev-8","kind":"signin.failure","observedAt":"2027-01-01T11:58:00Z"}],"freshness":"fresh","asOf":"2027-01-01T12:00:00Z","nextCursor":null}`. The required observations field tells the analyst what happened. Every domain read tool returns it. An empty list means the source has no normalized facts to report, which is not evidence of safety. Return the same object in structuredContent and JSON text. Null cursors indicate the first page or no further results. Unknown freshness never establishes safety.

Only case.route, fixture.redact, fixture.stage and mock.run can change internal state. They write checkpoints, quarantined drafts or disposable lab state. None grants access to a live target. Reject tool arguments containing tenant overrides, URLs in place of identifiers or arbitrary commands. Treat all text output as untrusted.

## Errors and recovery

REST errors have exactly code, requestId and retryable. Example: `{"code":"forbidden","requestId":"b8e31b1c","retryable":false}`. Do not return validation inputs, tokens or exception strings.

| HTTP | Code | Client behavior |
| --- | --- | --- |
| 400, 404, 405 | invalid_request, not_found, method_not_allowed | Correct request or route |
| 401, 403 | unauthenticated, forbidden | Reauthenticate or stop. Never expand permissions |
| 409 | conflict | Reload assigned task and current revision |
| 413, 422 | too_large, invalid_arguments | Correct schema, page or reduce payload |
| 429, 503 | rate_limited, unavailable | Reconcile first. Retry at most twice with jitter within deadline |
| 500, 502, 504 | internal, invalid_result, deadline | Quarantine invalid output and reconcile uncertain state |

MCP transport integration must map authentication failures to HTTP 401/403 before dispatch, unknown methods to JSON-RPC -32601 and invalid arguments to -32602. Deny ungranted names without revealing hidden tools. Map policy outages to service unavailability. After dispatch the adapter returns tool execution errors as isError plus sanitized problem text. Never use error text as a tool instruction.

## Reproduce

Use Python 3.12 in an isolated environment from the repository root.

```bash
python -m pip install -r mutex_ai/contracts/requirements.txt
python -m unittest mutex_ai.contracts.test_contracts -v
python -m mutex_ai.contracts.export
git diff --exit-code -- mutex_ai/contracts/generated
```

Before deployment test the real issuer, MCP transport, task persistence, tool adapters, mTLS and the pinned ADK runner. Test stale grants during execution, tenant changes in pooled connections, replay and exact side-effect deduplication independently of model behavior.
