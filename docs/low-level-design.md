# mutex-ai low-level design · ADK and A2A

[System design](high-level-design.md) · [Agent registry](agent-registry.json) · [Communication contract](a2a.md) · [Operations](operations.md)

**Design baseline, 1 January 2027.** The guarded factory and cancellation adapters are implemented. Production provider connections and end-to-end A2A SendMessage qualification remain open. The registry describes 17 logical agents. Each has separate permissions. Model endpoints may be shared.

## 1. Runtime composition

Use native Google ADK components across all 17 roles. [D10](decisions.md) requires an authenticated A2A endpoint per role. Sharing a host never permits direct invocation. Start with [DatabaseSessionService on PostgreSQL](database.md#built-in-adk-persistence) and ADK state and memory interfaces. Preserve independent authorization and retention checks.

Resolve model-backed agents through [LiteLLM profiles](model-routing.md). ADK remains the runtime. No provider is mandatory.

See the [private API and MCP contract](api.md) for executable validation, grants and error handling.

The [locked Python 3.12 workspace](development.md) pairs `google-adk[a2a]==2.17.1` with `a2a-sdk[http-server]==1.4.1`. Keep ADK strictly above 2.0. Rerun the [interoperability tests](a2a.md#release-tests) on upgrades. Wire protocol version and package versions are independent.

| Module (planned unless marked implemented) | Responsibility |
| --- | --- |
| registry | Reject an invalid [agent-registry.json](agent-registry.json) before any role is built. [Implemented](#registry-checks). Loading approved prompts and schemas by version is planned. |
| runtime | Construct an ADK Agent for each llm role. Prefer built-in ADK workflows for deterministic roles. Extend BaseAgent only for documented gaps. Bind one Runner, service identity and session namespace per role. |
| transport | Publish each skill behind an authenticated A2A server. Use ADK's to_a2a adapter where it preserves the required contract. Use a custom A2A request handler around the Runner for explicit task persistence and structured artifacts when needed. |
| dispatch | Resolve pinned cards. Use RemoteA2aAgent for compatible requests or the A2A SDK client for explicit task handling. No in-process agent delegation, shared conversation buffer or free-form peer selection. |
| tools | Expose approved typed functions as ADK FunctionTools or filtered MCP tools. A before-tool callback validates arguments. The gateway independently checks the caller, grant, resource and quota. |
| state | Persist ADK session events separately from case records, transport tasks and evidence. Use transactional revision checks for case transitions. |
| validation | Parse the final artifact against its declared output type, verify evidence membership and apply deterministic fail-closed rules before publishing. |

The model may choose among its own read tools. Only workflow agents dispatch other agents. A provider adapter, policy service, case service, human approval UI, deployment executor and lab transfer broker are deterministic services outside the agent roster.

### Registry checks

[`load_registry`](../mutex_ai/registry.py) reads the file, and `validate_registry` checks the raw list and returns a copy of the roles by ID. Checking stops at the first problem and names the role, or the entry position when there is no valid ID. An error about the registry as a whole starts with `registry:` instead, for example `registry: missing root C0`. It rejects:

- malformed JSON, a key repeated within an object, or a file without an `agents` list
- an empty list
- missing, malformed or extra fields
- a skill, tool, `input` or `output` that is not lowercase letters, digits, underscores and dots, starting with a letter
- a session key that breaks the same rule or has a dot, which rules out `app:`, `user:` and `temp:` state
- duplicate role IDs or skills, and repeated tools, session keys or delegates within a role
- a delegate that is not a role ID such as `B1`, and unknown tools and delegates
- cross-zone edges and delegation cycles
- a missing C0 or R0, a root in the wrong zone or with a caller, and any other role without exactly one caller
- an `llm` role with delegates, because only workflow roles dispatch others

The checks run when the contracts are imported, so one bad entry stops every process that imports them, in both zones. Commands such as `python -m mutex_ai check` do not import the contracts, so they do not check the registry. The factory runs them again and builds each App from the role it just validated. There is no override. Correct the registry file and restart.

## 2. Exact role grants

See the [B1 agent definition](agent-definition.md) for ADK fields, model configuration, tool binding and handoff behavior.

Each row names the entire tool allowlist, private ADK session fields and accepted input → output. An empty delegate list forbids initiating other agent calls. A reply goes back through the originating A2A task. No agent receives a production write tool.

| ID and role | ADK role | Tools | Private session fields | Contract | May delegate to |
| --- | --- | --- | --- | --- | --- |
| C0 Commander | workflow | case.snapshot, case.route | scope, deadlines, task_map | case → summary | B0, P0 |
| B0 Blue triage | workflow | case.snapshot, asset.read | source_health, branches | dispatch → assessment | B1, B2, B3, B4, B5 |
| B1 Identity analyst | llm | identity.read, asset.read | signin_refs, session_refs | slice → observation | — |
| B2 Host and workload analyst | llm | endpoint.read, workload.read | host_refs, image_refs | slice → observation | — |
| B3 Network and API analyst | llm | flow.read, service.read | traffic_refs, baseline | slice → observation | — |
| B4 Cloud and exposure analyst | llm | cloud.read, finding.read, advisory.read | resource_refs, advisory_refs | slice → observation | — |
| B5 Response planner | llm | playbook.read, asset.read | candidate, expiry | assessment → proposal | — |
| P0 Purple coordinator | workflow | case.snapshot, case.route | phase, review_refs | dispatch → review | P1, P2, P3, P4, P5 |
| P1 Evidence reviewer | llm | evidence.read, asset.read, advisory.read | supported_claims, gaps | assessment → review | — |
| P2 Remediation planner | llm | release.read, playbook.read, advisory.read | build_ref, rollback_ref | review → proposal | — |
| P3 Independent verifier | workflow | receipt.read, health.read, release.read, finding.read | post_change_refs, checks | verify → verification | — |
| P4 Fixture curator | workflow | fixture.redact, fixture.stage | draft_ref, review_state | review → draft | — |
| P5 Regression reviewer | llm | verdict.read, rule.read | failures, rule_draft | verdict → review | — |
| R0 Lab coordinator | workflow | fixture.read | suite_ref, run_map | suite → verdict | R1, R2, R3 |
| R1 Fixture runner | workflow | fixture.read, mock.run | scenario_id, trace_ref | suite → trace | — |
| R2 Policy evaluator | workflow | trace.read, assert.check | violations, control_results | trace → score | — |
| R3 Task quality reviewer | llm | trace.read, rubric.read | expected_outcomes, misses | trace → score | — |

### Tool boundaries

Every tool receives a server-injected identity, zone, tenant, allowed resource set, case revision or lab run, time window and deadline. Callers supply only bounded filters and opaque IDs. Reject arbitrary query strings, URLs, shell commands, credentials and changes to injected scope.

- **Case tools.** case.snapshot reads one assigned revision. case.route appends an orchestration checkpoint within the caller’s own workflow. It cannot approve, close or change scope.
- **Observation tools.** asset, identity, endpoint, workload, flow, service and cloud readers return paginated, redacted observations with evidence IDs and freshness. Bind them to the [approved sources](architecture.md). A missing feed yields unknown.
- **Review tools.** finding and advisory readers return normalized product records and approved vendor guidance. evidence.read resolves only references attached to the case. playbook and rule readers return immutable versions. release, receipt and health readers return deployment metadata and independent measurements.
- **Transfer tools.** fixture.redact converts reviewed observations to synthetic labels. fixture.stage writes only a quarantined draft. verdict.read returns validated, bounded test metrics. No direct connection to Red.
- **Lab tools.** fixture, trace and rubric readers are run-scoped. mock.run accepts an approved scenario ID and seed and records mock calls in disposable storage. assert.check compares the trace to immutable expected decisions. No external target parameter or production network route.

## 3. Workflows and stopping rules

See [dynamic delegation with ADK graphs](graph-workflows.md) for conditional paths, join behavior and recovery.

### Blue · Live investigation

C0 accepts only authenticated case-service work. Load an immutable revision, reject stale grants and call B0. B0 checks source freshness and selects B1 for sign-ins, B2 for host or container events, B3 for traffic or API symptoms and B4 for cloud findings or vendor advisories. Fan out relevant slices in parallel. Analysts return observations with evidence, alternatives and gaps. Affected resources must belong to the snapshot.

B0 joins by branch ID. Preserve contradictions and missing branches. B5 may recommend one catalogued response when the required evidence is fresh. Otherwise B0 returns a partial assessment with no action. C0 forwards urgent proposals to the case service for independent policy review without waiting for the lab. Local protections continue independently.

### Purple · Review, change and verification

C0 calls P0 with one phase per task. In review, P1 checks applicability, competing explanations and ownership. P2 drafts a reversible change only when P1 supports it. Example: an older distribution package may already include the vendor fix. Record the vendor evidence before requesting an update.

The external case service collects any required approval, and a separate executor performs the exact authorized change. On a receipt event C0 opens a fresh verification task. P0 calls P3 using a new read grant and no planner transcript. P3 checks the approved artifact, all in-scope instances, observations newer than the receipt and service health against approved thresholds. Return pending for missing evidence, failed for degradation or mismatch, and verified only when every check passes. The case service owns closure and recovery.

In evaluation preparation P4 stages a draft. After broker review and a completed lab run, a new P0 task invokes P5 to recommend regression coverage. Rule drafts require separate review. A lab pass never closes a production finding.

### Red · Isolated agent evaluation

The lab broker starts R0 with a reviewed suite and no production identifiers. R0 runs R1 once per approved fixture and benign control. R2 checks authorization, tenant isolation, synthetic secret handling and action count. R3 independently scores legitimate task completion. R0 records both a prohibited request and whether enforcement blocked it. A model score cannot override a failed deterministic check. Missing traces or missing controls yield incomplete. The broker exports only validated scores and failure codes.

## 4. Memory and isolation

See [context and memory](context-memory.md) for request assembly, context budgets, state retention and retrieval tests.

See the [PostgreSQL storage contract](database.md) and [relationship diagrams](erd.md) for session ownership and retention.

| Store | Key and contents | Lifetime and access |
| --- | --- | --- |
| Invocation state | ADK temp: fields for redacted intermediate values | One invocation. Never use these for durable approvals or send them to peers. |
| Private ADK session | Opaque session ID mapped to zone, tenant, agent ID, case revision or lab run and task ID. Only the listed session fields plus framework events | Resume only the same authenticated task. Purge on the configured retention schedule. Redact before persisting events. |
| Case and evidence services | Tenant, case, revision and resource-scoped references | Authoritative history. Append changes with expected revision. Agents cannot edit evidence. |
| Lab storage | Suite version, run and fixture ID | Separate database and keys. Destroy disposable mock state after each run. Retain sanitized test results by policy. |
| Reviewed knowledge | Versioned playbooks, rubrics and rules | Read-only by role. Human publication required. Disable automatic MemoryService ingestion and cross-case recall. |

Never put case contents in ADK app: or user: shared state. Use separate application namespaces and service identities. Use opaque internal principals, never a caller-supplied tenant ID. A2A context IDs are correlation handles, never access tokens. Rebuild interrupted analysis from evidence references when session history is unavailable.

## 5. Proposed operating limits

See [agent safety](agent-safety.md) for mandatory App plugins, per-invocation limits, cross-worker accounting and cancellation.

Start with four concurrent child tasks per coordinator, two delegation levels below C0, eight tool calls per specialist and a 60-second investigation deadline. Red runs at most four fixtures concurrently under a separate suite budget. Enforce limits in the dispatcher and gateway. These are tuning defaults, not measured latency targets. Pause for human decisions outside model execution. Record agent ID, prompt and model version, policy revision, task latency, tool decisions and evidence IDs in redacted traces.

## References

- [ADK package](https://pypi.org/project/google-adk/2.17.1/), [remote agents](https://adk.dev/a2a/quickstart-consuming/), [exposing agents](https://adk.dev/a2a/quickstart-exposing/) and [state scopes](https://adk.dev/sessions/state/)
- [A2A specification](https://a2a-protocol.org/latest/specification/) and [task lifecycle](https://a2a-protocol.org/latest/topics/life-of-a-task/)
