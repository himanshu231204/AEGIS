# Case service

[High-level design](high-level-design.md) · [Database](database.md) · [Policy](policy.md) · [Supervisor](supervisor.md) · [Backlog](contributor-backlog.md)

**Proposed. Not implemented.** The policy service and supervisor already enforce the revision rules below. No code yet opens cases, links events or admits C0 work. Until this service exists, tests insert those rows directly.

The case service is a deterministic operations-zone service. It is not an agent and never calls a model. It is the only component that opens cases, creates revisions, starts C0 and closes cases. Agents return references. They cannot change a case.

## Responsibilities

| Step | Input | Result |
| --- | --- | --- |
| Correlate | Accepted event or finding | Linked to one open case or a new one |
| Snapshot | Case and its waiting evidence | Immutable revision with case_evidence links |
| Admit | Current revision | Task, session, grant and queue entry for C0 |
| Collect | Completed C0 task | State change, human review item or next admission |
| Close | Verified outcome or documented benign result | Closed case with reason and actor |

Connectors only store events and evidence. Policy decides authority. The supervisor schedules. The executor alone applies an approved change.

## Correlation

Start with fixed rules, no model. Open a case when a configured rule matches, for example repeated `signin.failure` events on one asset inside a time window. Attach later matches for the same tenant, asset and category to the open case. Derive work.reference from the rule, asset and window start. Its unique constraint makes duplicate delivery return the existing case.

Evidence that arrives between revisions needs a durable waiting list. Add a tenant-scoped table in a new append-only migration, with row security and one row per case and evidence item. Do not write to case_evidence early, because those links belong to a fixed revision.

## When to create a revision

Creating a revision for every event would keep replacing the investigation in progress. Evidence waits instead, and one new revision takes the whole batch.

| Condition | Action |
| --- | --- |
| New evidence, no root task running | Create a revision after the batching delay |
| New evidence, root task running | Wait until the task ends or its deadline passes |
| Proposal awaiting a decision | Wait, unless the reviewer requests more evidence |
| Scope, owner or asset membership changed | Call policy.stop for the running task, then create a revision |
| Evidence withdrawn or found to be wrong | Call policy.stop, then create a revision |

Each running investigation has a deadline, so waiting is bounded. Set the batching delay and the maximum wait per severity after measuring real event rates. At most one root task per case may be active.

If a revision is created while work is running, the runtime behaves as follows:

- A started root task and its children finish on their pinned revision. Retries keep that revision.
- A root task that has not started is canceled. New root work needs the latest revision.
- Superseded work can still read its pinned evidence and save a case.route checkpoint. Other write tools are refused.
- The database rejects an authorization for a proposal from an older revision. Generate a new proposal instead.

## Transactions

Lock the work row first in each transaction and recheck the caller's permission.

1. **Open or attach.** Insert work, cases and the waiting evidence together. Repeating it changes nothing.
2. **Snapshot.** Read the highest version, insert the next revision and its case_evidence links, then clear those waiting rows.
3. **Admit.** Insert the C0 task and session. Issue the grant with resource IDs resolved from that revision, then enqueue. policy.issue and Supervisor.enqueue currently open their own transactions, so reconcile a partial admission by task ID. Never create a second task for the same job key.
4. **Collect.** Accept a result only from the completed task of the expected job. Mark a superseded result as such and use it as context only. Then create the next revision if evidence is waiting.
5. **Close.** Require no active task, no unresolved effect and no waiting evidence. Record the actor and reason.

Shared budgets are per revision and cannot be refilled. Size them for every planned task times its allowed attempts. A limit per case across revisions is still [open](#open-decisions).

## States

Store these values in work.state. Policy permits agent work only in the states marked active.

| State | Active | Leaves when |
| --- | --- | --- |
| open | Yes | C0 is admitted |
| investigating | Yes | C0 completes or fails |
| review | Yes | A person or rule requests evidence, authorizes or closes |
| authorized, executing, reconciling | No | The executor reports a receipt or an unknown outcome |
| verifying | Yes | P3 reports verified, failed or pending past its deadline |
| recovery | No | The operator returns the case to review |
| closed | No | New related evidence reopens it as open |

Policy also accepts the older value active. New code should use the names above. A failed investigation moves to review with its gaps. It is never closed automatically.

## Acceptance tests

- Deliver one event twice and concurrently. Expect one case and one evidence link.
- Deliver events continuously during an investigation. Expect it to finish, then exactly one new revision containing all waiting evidence.
- Crash between admission steps. Expect one runnable C0 task after recovery.
- Change scope during a run. Expect the old task to stop and no new reads under its grant.
- Attempt another tenant's asset, a stale proposal, closure with active work and a second concurrent root. Expect refusal with an audit record.

## Work breakdown

These tasks are not in GitHub yet. The [identity investigation demo](https://github.com/himanshu231204/AEGIS/milestone/5) needs the first three.

| Task | Depends on |
| --- | --- |
| Waiting-evidence migration and open-or-attach transaction | — |
| Revision snapshot with the batching rules | Open or attach |
| C0 admission, reconciliation and result collection | Snapshot |
| Review, closure and reopen transitions | Admission |
| Correlation rules for sign-in events with a benign control | Open or attach |

## Open decisions

- Who owns correlation rules, and which first rule is useful for the chosen pilot service.
- Batching delay and maximum wait for each severity.
- A spending limit per case or tenant that new revisions cannot reset.
