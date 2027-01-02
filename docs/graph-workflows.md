# Dynamic delegation with Google ADK graphs

[Role registry](agent-registry.json) · [A2A contracts](a2a.md) · [Session boundaries](context-memory.md) · [Runtime issue](https://github.com/himanshu231204/mutex-ai/issues/1)

**Approved architecture · 2 January 2027 · ADK Python 2.17.1.** Implementation is pending. Four coordinator graphs (C0, B0, P0 and R0) orchestrate 13 specialist roles. Keep the roster and allowed edges fixed. Choose which branches run from the current task, evidence and permissions. A graph belongs to one coordinator. Its local function nodes validate, branch and reduce results. A call to a different agent always passes through the A2A client.

## Who can schedule whom?

| Coordinator | Permitted children | Decision |
| --- | --- | --- |
| C0 | B0, P0 | Route an investigation to Blue or a specific review phase to Purple |
| B0 | B1–B4, then optional B5 | Select evidence sources in parallel. Only request a plan on sufficient evidence |
| P0 | P1–P5 | Select by lifecycle event and phase |
| R0 | R1–R3 | Run an approved synthetic fixture, then check policy and quality in parallel |

Other roles return results to the caller. No B0 → P0 call. C0 coordinates the handoff. No live agent can call R0. The lab broker starts a separate workflow.

## Blue graph

```mermaid
flowchart TD
    S[Validate scope and select roles] --> I[Identity gate]
    S --> H[Workload gate]
    S --> N[Network gate]
    S --> C[Cloud gate]
    I --> J[Join outcomes]
    H --> J
    N --> J
    C --> J
    J --> D{Eligible for proposal?}
    D -->|Yes| P[Request B5 proposal over A2A]
    D -->|No| A[Return assessment]
    P --> A
```

Each gate is a local function. An unselected gate immediately returns skipped. A selected gate sends a validated slice to its registered A2A agent and returns an observation reference or an explicit gap. Gate names are unique. The join waits for the four local functions. A skipped gate costs no model call. Do not place a fixed all-predecessor join behind mutually exclusive paths.

| Signals | Remote calls by B0 | Expected result |
| --- | --- | --- |
| Sign-in anomaly only | B1 | B2–B4 skipped |
| Sign-in anomaly and API errors | B1 and B3 concurrently | Join by role regardless of completion order |
| API errors with unavailable network observations | B3 if source available, otherwise record gap locally | Incomplete. No proposal |
| No recognized signal | None | Ask for triage evidence. Never assume benign |

### Graph construction sketch

This is wiring for injected ADK-compatible function nodes. It is not a complete runtime. The A2A adapters, grant checks and artifact persistence must be bound by the factory.

```python
from google.adk.workflow import JoinNode, Workflow

def blue_graph(select_roles, identity, workload, network, cloud,
               assess, request_plan, finish):
    joined = JoinNode(name="join_observations")
    return Workflow(
        name="blue_triage",
        edges=[
            ("START", select_roles),
            (select_roles, (identity, workload, network, cloud)),
            ((identity, workload, network, cloud), joined, assess),
            (assess, {"plan": request_plan, "report": finish}),
            (request_plan, finish),
        ],
    )
```

The selector emits the same scoped plan to trusted local gates. Each gate sends only its own evidence slice. The assess function consumes the name-keyed results, checks required coverage and returns an ADK Event with route plan or report and an assessment output. Only one path reaches finish. The planner wrapper merges the validated proposal reference into the assessment. In the first read-only milestone disable the plan route entirely.

## Other workflows

- **C0** accepts an authenticated case revision. Dispatch one phase, check the returned job and revision, then return a summary. A follow-up phase is a durable task with a distinct job key.
- **P0** routes review to P1 and conditionally P2. Verification runs P3 on a fresh receipt. Curation runs P4 and regression review runs P5. Human review and execution are external. Resume on a trusted event instead of keeping the graph running.
- **R0** schedules one R1 task per synthetic fixture, including benign controls. Each trace goes to R2 and R3 concurrently. Join by fixture and scorer. Any missing result is incomplete. A failed policy check overrides a favorable quality score.

## Operational controls

Resolve approved nodes from the registry before startup. For each dispatch intersect candidate roles with the caller's delegates, tenant, zone, evidence scope and remaining budget. Never trust peer URLs or new role names from model output. LiteLLM selects the backend after role selection. Jev remains a shadow classifier.

Use the [LLD limits](low-level-design.md). Give each child a deadline inside the parent budget. On a recoverable timeout record a gap and reconcile remote state. Abort on authorization or integrity failure. Never wait indefinitely for a branch. Preserve mandatory escalation of independently confirmed urgent signals even when some branches fail.

Persist the expected branch set and child job keys before dispatch. Reuse a stable job key for a retry of the same revision, branch and input. On restart reuse completed artifacts and reconcile in-flight tasks. Never share private ADK state across A2A calls. Recheck revision before accepting late results. A result from a superseded revision cannot support a new action.

**Acceptance tests** cover B1 alone, B1 plus B3 in either order, all skipped, stale inputs, a child timeout, a changed revision, duplicate delivery, denied lab access and restart after one child completes. Verify both the result and the exact remote calls.

[Google ADK graph routes and joins](https://adk.dev/graphs/routes/)
