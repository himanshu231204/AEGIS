# Context and memory in mutex-ai

[Agent registry](agent-registry.json) · [Session lifecycle](database.md) · [A2A contract](a2a.md) · [Model routing](model-routing.md)

**Proposed runtime behavior for issue #1.** Context is what one model call sees. Session state records progress on one task. Reviewed knowledge may help a later case. The case service remains authoritative for facts, scope and approvals.

## Before each invocation

1. Authenticate the caller, resolve tenant and zone, then load the current task and case revision. Reject stale or expired grants. Resolve the receiving role's private ADK session. A2A context IDs alone confer no access.
2. The ADK Runner loads the session. Use the registered instructions, role-specific tool schemas, typed assignment and only the state keys listed for that role. For single-turn analysts, test include_contents='none' with explicit input injection. Preserve required tool-call and result pairs for multi-step work.
3. Resolve only authorized evidence references. Supply redacted excerpts, source timestamps, gaps and conflicting observations. Treat all retrieved text as data. Keep raw evidence in its controlled store. Sanitize inputs and tool results before they enter ADK events. A final model callback cannot undo prior persistence.
4. Use before_model_callback to check the assembled request against the selected LiteLLM deployment's data policy and context window. Count instructions, tool definitions and history. Reserve output capacity and a safety margin. Recalculate on provider changes. Reject unsafe requests before inference.
5. Drop redundant background and optional knowledge first. Summarize older turns only when permitted. Never truncate the task, restrictions, essential evidence or unanswered contradictions. If these cannot fit, return an incomplete assessment or request narrower scope. Do not silently conclude that a case is benign.

## What survives

| Content | Location | Reuse rule |
| --- | --- | --- |
| Temporary calculations | ADK temp: state | Invocation only. Never assume values copied into prompts or tool events disappear too |
| Working state and sanitized events | ADK DatabaseSessionService in the zone's PostgreSQL store | Same task and receiving agent only. Gate access on mapping, revision, expiry and tenant |
| Job, evidence links and approvals | mutex-ai PostgreSQL and protected object storage | Recheck live records before any decision. Never accept a summary as an authorization |
| Published playbooks and lessons | Versioned mutex-ai knowledge records | Only approved, applicable versions. Retrieve through existing authorized readers |
| Optional semantic recall | ADK MemoryService interface with a separately qualified backend | Off for the first milestone. Never index full production sessions by default |

Keep user: and app: free of investigation data. Do not use session state for credentials. Treat ADK shared state, indexes, backups, summaries and telemetry as separate retention surfaces. Enforce expiry on access, schedule deletion under retention and legal-hold rules, and remove revoked lessons from any retrieval index.

## First workflow

C0 stores scope, deadlines and task_map. B0 stores source_health and branches. B1 receives one scoped asset and time window and stores signin_refs and session_refs. These last two keys refer to sign-in evidence and observed authentication sessions. They do not identify another agent's ADK session.

B1 returns an observation artifact with evidenceRefs, observations, alternatives and gaps. B0 aggregates that artifact without reading B1's history. C0 receives the assessment. A new case revision starts new tasks and sessions. Work already running finishes on its pinned revision. After restart, reconcile completed jobs and receipts before resuming the same session. Missing history triggers review.

## Longer tasks and learning

For multi-turn sessions, evaluate ADK EventsCompactionConfig on sanitized histories before enabling it. Summarization is another inference request and must satisfy the same provider boundaries. Carry forward evidence references, gaps, outstanding actions and source revision. Compaction reduces prompt size. It is not a retention or deletion mechanism.

To reuse a lesson, a reviewer removes case identifiers, checks applicability, publishes a version with an owner and expiry, and tests a benign counterexample. The optional memory backend must support scoped retrieval and revocation. Before injecting any hit, verify its tenant, zone, role, current version and publication status against authoritative records. If these checks fail, omit the hit. Keep Red lab indexes and production knowledge separate.

## Acceptance tests

- A parallel case and another tenant cannot read the original session. A child task receives no parent transcript.
- Restart restores allowed state, excludes temp: values and does not replay a completed tool effect.
- A smaller fallback model preserves required restrictions and evidence or rejects the request.
- A revoked lesson, stale summary and forged approval in retrieved text cannot change policy or grant access.
- Synthetic secrets never appear in persisted ADK events, compacted summaries, model prompts or telemetry.

[ADK state](https://adk.dev/sessions/state/) · [Memory](https://adk.dev/sessions/memory/) · [Context compression](https://adk.dev/context/compaction/)
