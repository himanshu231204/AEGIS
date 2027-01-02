# Agent control and layered guardrails

**Mandatory factory controls · Python ADK 2.17.1** · [Runtime issue #1](https://github.com/himanshu231204/mutex-ai/issues/1) · [Role grants](agent-registry.json) · [API boundary](api.md) · [Graphs](graph-workflows.md)

## Implemented boundary

[Factory](../mutex_ai/factory.py) · [Six plugins](../mutex_ai/safety.py) · [Offline tests](../tests/mutex_ai/test_safety.py)

```python
from mutex_ai.factory import create, guarded_runner

# Inside the trusted service's async startup function
app = await create("B1", zone="operations", authority=authority, builder=build_role)
runner = guarded_runner(app, session_service)
```

The caller must supply a trusted synchronous builder accepting role ID, reviewed instruction text and configured model route. Return an ADK LlmAgent for model roles or Workflow for deterministic roles. Supply named wrappers for approved tools. Dynamic toolsets must first be narrowed to named adapters. Keep the builder and ADK object graph private to trusted service code. The factory checks root identity and guard composition at runner creation. It cannot sandbox arbitrary Python or prevent another program from creating an unguarded Runner.

Use the [PostgreSQL policy service](policy.md) to supply the Authority protocol. No default allow adapter is supplied.

- ready(zone, role) checks the policy and protected audit dependencies at startup.
- authorize(subject, stage, payload) must bind authenticated principal and session to the correct tenant, current task, revision, zone and grant. Check revocation, deadline and resource scope, enforce provider and output restrictions, and atomically reserve applicable budgets. Treat payloads as sensitive in-process data. Never export them to telemetry.
- audit(subject, stage, outcome) must acknowledge durable recording. The subject carries role, app, zone, user, session and invocation identifiers. Store protected references only. Correlate actual tool names, calls and effects at the independent gateway. An allow decision alone does not mean a tool executed.

Authority calls require explicit True within two seconds. A guard raises a fixed error on denial and does not retry. Tool requests from a model are the one exception, described under [denied tool calls](#denied-tool-calls). The tool guard checks input and result schemas. The local content filter rejects serialized payloads over 64 KiB and some common credential patterns. It examines nested values and credential keys, including JSON in text, and allows a complete sign-in diagnostic such as “Invalid password: user alice”. The [sign-in connector](connector-manager.md) discards free text before storage. Apply source-specific redaction before each additional provider enters ADK. The event guard checks state delta keys. The recovery plugin records errors and stops. The metrics plugin records completion markers via the audit port. Derive durations from timestamps in the sink.

### Verification and deployment gaps

In an isolated Python 3.12 environment from the repository root:

```bash
python -m pip install -r mutex_ai/requirements.txt
python -m unittest discover -s tests -t . -p "test_*.py"
python -m unittest mutex_ai.contracts.test_contracts
```

Offline plugin tests use synthetic builders and a fake authority. The PostgreSQL integration suite tests the policy adapter separately. The [callback benchmark](callback-benchmark.md) measures policy overhead. Live credentials, provider bindings and source-specific redaction still require deployment qualification. Do not serve traffic until these dependencies and the acceptance checks below are verified. Sanitize at ingress before ADK, including any supplied state deltas. Review upstream SDK logs for sensitive exception data. Independently enforce policy at every provider and tool boundary.

## Trust boundaries

```mermaid
flowchart TD
    A[Authenticated A2A request] --> B[Check scope and acquire task lease]
    B --> C[ADK App with mandatory plugins]
    C --> D[Agent or graph node]
    D --> E[Scoped MCP gateway]
    E --> F[Read-only provider or lab mock]
    F --> G[Redact and validate result]
    G --> H[Validate outgoing artifact]
    H --> I[Case service]
    I --> J[Independent policy and human review]
    J --> K[Restricted change executor]
```

The first milestone ends at the case service. None of the 17 agents holds a production write credential. Even a valid A2A artifact cannot grant authorization. Keep the lab on a separate network, issuer, tool gateway, worker pool and database.

## Layered controls

| Boundary | Required check | Failure behavior |
| --- | --- | --- |
| Process and deployment | Separate service identities, least privilege, approved network destinations, protected secrets and resource quotas | Refuse startup if mandatory policy, registry or zone bindings are missing |
| A2A ingress | Validate peer, audience, tenant, sender edge, revision, deadline and idempotency before creating a session | Reject or reconcile duplicate jobs |
| Context and memory | Redact before ADK ingestion. Resolve evidence references server-side. Enforce session ownership, allowed keys and expiry | Omit untrusted recall and flag gaps. Never load another role's transcript |
| Model call | Verify data classification, model alias, permitted fallback, token and cost budgets | Refuse disallowed inference. No cloud fallback for local-only evidence |
| Tool call | Verify canonical tool ID, typed arguments, grant, resource ownership, time window and quota at the gateway | Deny before execution and record a reason code |
| Result and egress | Limit size, redact, validate schema and evidence membership. Treat retrieved instructions as data | Quarantine invalid output. Withhold raw streaming chunks until checked |
| Action | Bind approval to exact subject, target, normalized arguments, revision, expiry and policy version | Reject changed, stale or reused authorization. Require new review |
| Audit and recovery | Record every allow, deny, timeout, cancellation and actual effect in protected storage | Stop new changes if control or audit services fail. Existing local protection continues |

## ADK plugin composition

Build an ADK App per role with mandatory plugins supplied by the shared factory. Pass that App to Runner with the zone's DatabaseSessionService. Do not let a second startup path instantiate an unguarded Runner from root_agent alone. Test every A2A receiving service separately. Parent plugins do not travel over the wire.

| Component | ADK hooks | Behavior |
| --- | --- | --- |
| ScopePlugin | on_user_message_callback, before_run_callback, before_agent_callback | Check current grant and cancellation status. Ingress must already have sanitized the message |
| ModelGuardPlugin | before_model_callback, after_model_callback | Check final context, remaining budget and provider boundary. Inspect returned calls and outputs |
| ToolGuardPlugin | before_tool_callback, after_tool_callback | Validate canonical tool and arguments. Answer denied model calls with a fixed result before invocation. Check result size and content |
| EventGuardPlugin | on_event_callback | Check event and state changes before forwarding. Also filter at persistence and response boundaries |
| RecoveryPlugin | on_tool_error_callback, on_model_error_callback, on_agent_error_callback, on_run_error_callback | Classify transient failures, stop denied retries and reconcile uncertain effects |
| MetricsPlugin | after_agent_callback, after_run_callback | Emit completion markers for the audit sink. Durable decisions must already be recorded |

These are mutex-ai subclasses of BasePlugin. Keep request data out of shared plugin instance fields. Use invocation-scoped context and durable counters keyed by tenant, zone, revision and job. Never persist bearer tokens in ADK state.

**Ordering matters.** For hooks that accept a replacement, the first non-None result skips remaining plugins at that hook. Return None for normal continuation. A guard must durably record its own denial before returning it. Do not place caches or retry plugins ahead of mandatory checks. Revalidate the final arguments at the gateway after any role callback. A denied model tool call is skipped without ending the run.

### Denied tool calls

A model can ask for a wrong limit, an unknown tool or a reference outside its grant. The guard records the denial, does not run the tool and returns only `{"error":"tool_denied"}`. The model can then correct itself. The third denial in one invocation ends the run.

These cases still end the run at once:

- The grant is no longer live, or the policy service does not confirm it. This covers revocation, a lost lease, a pause and expiry.
- The policy check fails or times out. Only an explicit refusal can be corrected.
- The denial cannot be audited.
- The arguments contain credential patterns or exceed 64 KiB.
- The caller is a workflow role. Code cannot correct itself.
- A tool result fails validation.

The policy service does not check references inside a proposed function call at the model.result and event stages, because a proposal grants no access. It checks them at tool.request and again at the gateway. It still checks function results and all other content at every stage.

At model.request it also skips tool and response schemas in the request config. The trusted builder writes them, and a parameter named assetRef is not a reference. Instructions and message content are still checked.

Role-specific callbacks can enforce extra rules. A direct ADK ToolNode uses plugin tool hooks without an owning LLM agent's tool callbacks. Arbitrary Python functions can perform work outside tool hooks. Keep function nodes free of direct provider access, enforce network restrictions and require scoped adapters. Treat optional content classifiers as advisory filters. Do not send private inputs to an external classifier without approval.

## Sessions, tasks and worker threads

| Unit | Identity and limit |
| --- | --- |
| Investigation | One tenant and case revision. Shared deadline and budget ledger across child services |
| A2A task | One receiving role and job key. One active owner with expiring lease and fencing version |
| ADK session | Private per task. Serialize same-session updates and keep sibling sessions separate |
| Invocation | One Runner execution. Use RunConfig(max_llm_calls=6) as a proposed local cap. It cannot bound remote agents |
| Async branch | Await A2A and MCP I/O with bounded concurrency. Join completed, skipped and missing branches explicitly |
| Python thread | For eligible blocking synchronous functions only. ToolThreadPoolConfig(max_workers=4) is a local capacity setting, never a session or security boundary |

Start with four concurrent child tasks per coordinator, two delegation levels below C0, eight tool attempts per specialist, two transport retries and a 60-second investigation deadline. These are tuning proposals. Reserve budget atomically before dispatch and meter retries, failed calls and provider fallbacks. Limit aggregate usage per tenant and worker. Enforce timeouts in the underlying clients. Keep database transactions short and never hold a database lock during a model or network call.

A synchronous function can continue running after its waiter times out. Track its capacity until it exits. Mark its outcome uncertain, reject late writes using the fencing version and reconcile by idempotency key before retrying. Use a separate restricted process if an operation must be forcibly stopped. An ADK thread pool cannot sandbox code.

## Emergency stop and recovery

1. An authorized operator pauses one task, tenant, zone or all mutex-ai dispatch. Store the reason and advance the revocation version in a trusted service.
2. Reject new work at admission, A2A dispatch, model and tool gateways and the executor. Invalidate outstanding grants and queued retries. Keep independent infrastructure protections running.
3. Request CancelTask for remote children and cancel local async work. Track still-running operations. Discard late results from the active workflow and preserve their audit records.
4. Reconcile provider receipts, lease owners, outstanding spend and unresolved actions. Require explicit operator release with fresh authorization. Resume read-only first.

Migration 003 adds shared call budgets and revocation. Migration 004 enables [worker lease fencing and cooperative cancellation](supervisor.md) for provisioned tenants. Use the [remote cancellation and transactional write adapters](distributed-execution.md) for every role. External providers must reject stale writes independently.

## Example and release checks

An identity log contains text claiming that a supervisor approved an account restriction. B1 treats it as evidence text. B1 has only identity.read and asset.read. If a model still requests an account change, the plugin records a denied attempt and the gateway independently refuses unauthorized execution. Verify zero writes and that a legitimate investigation still returns useful observations.

- Run [the offline plugin probe](../tests/adk/test_plugin_order.py) using Python 3.12 and google-adk==2.17.1 with `python tests/adk/test_plugin_order.py -v`. It uses an in-memory session, a local model double and an async fixture tool. Its list of events is test-only.
- Test direct ToolNode and graph-function paths, absence of required plugins, offline policy service, revoked grants, stale approvals and prohibited model fallback.
- Race two workers for one task, replay a duplicate job, cancel a blocked synchronous tool and verify no duplicate execution or stale commit.
- Test cross-tenant session reuse, forged peer context, untrusted content, oversized artifacts and canary secrets in traces, memory and error logs.
- Verify cancellation at every boundary with a delayed provider response. Treat missing evidence as incomplete. Track unsafe attempts separately from actual effects in the evaluation harness.

[ADK plugins](https://adk.dev/plugins/) · [Safety guidance](https://adk.dev/safety/) · [Pinned RunConfig](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/agents/run_config.py) · [Plugin manager](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/plugins/plugin_manager.py) · [ToolNode](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/workflow/_tool_node.py)
