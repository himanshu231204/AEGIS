# Case service

[Service](../mutex_ai/cases.py) · [Migration](../db/006_cases.sql) · [Tests](../tests/integration/test_cases.py) · [High-level design](high-level-design.md) · [Database](database.md) · [Policy](policy.md) · [Supervisor](supervisor.md) · [Backlog](contributor-backlog.md)

**Experimental.** The service opens cases from stored sign-in events, creates revisions, admits C0, collects its result and lets a person close or reopen the investigation. It is tested against a disposable PostgreSQL with synthetic events. No C0 agent exists yet, so an admitted task waits in the queue until a worker can run it. See [what is not built](#not-built).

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

## Run the service

1. Stop the connector collectors and apply [006_cases.sql](../db/006_cases.sql) after 005 in the operations database. It numbers existing events, which rewrites the events table and blocks it meanwhile. It does not apply to the lab. Then apply [007_case_list.sql](../db/007_case_list.sql), which adds two indexes and blocks writes to work and case_control while it builds them. Use [make migrate](development.md) for ledger-managed databases.
2. Use a dedicated non-owner role without BYPASSRLS. In addition to the [policy](policy.md) and [supervisor](supervisor.md) privileges, grant INSERT on work, cases, case_scan, case_control, case_inbox, revisions, case_evidence, tasks and sessions. Grant UPDATE(state) on work, UPDATE(closed_at, closed_seq, revision_limit, skipped) on case_control, UPDATE(rev, withdrawn_at) on case_inbox and UPDATE(position) on case_scan. Grant SELECT on the tables it reads.
3. Give the service principal case.manage, policy.issue, scheduler.submit, scheduler.cancel and invoke:C0. Give reviewers case.review. A reviewer must be a human principal, and the host must authenticate them before calling the service.
4. Call tick() on a schedule, for example every few seconds. Several instances may run. The tenant lock serializes them.

```python
from mutex_ai.cases import SIGNIN_FAILURES, CaseService, Target

service = CaseService(policy, service_id, [SIGNIN_FAILURES], Target(endpoint_key, card_digest))
service.tick()
service.list_cases(state="investigating", asset=asset_id)
service.status(reference)
service.close(reviewer_id, reference, version)
```

list_cases() requires case.manage and returns dictionaries containing reference, state and asset. Both keyword filters are optional and combine when supplied. Without a state filter it omits closed cases, so closed history cannot push open work out of the result. Pass state="closed" to list them. A state outside the [states table](#states) or a malformed asset ID raises ValueError.

Results are limited to the newest 100 matching cases, ordered by creation time and then work ID descending. There is no cursor and no sign that older matches were left out, so narrow the filters when 100 cases are returned.

The list is informational. It reads one snapshot in a read-only transaction and does not take the tenant lock, so it cannot delay heartbeats, queue claims or policy stops. The permission check uses the same snapshot, so a revocation that commits during the call applies to the next one. Actions such as close() recheck authority under the lock.

A C0 worker calls request(task) to rebuild its [A2A request](a2a.md) and check it against the digest stored at admission. Each step is a single short transaction. After a crash, the next tick continues from the last committed step.

## Correlation

Rules are trusted deployment configuration. They use no model, and event content cannot change them. A Rule names its trigger kinds, threshold, window, context kinds, priority, batching delay and limits.

The included rule, signin-failures, opens a case when one asset has five failed sign-ins or invalid passwords within five minutes. These numbers are starting values. Tune them on the pilot service. It also attaches successful sign-ins within five minutes of a failure, so B1 can see whether an attempt worked.

- Each rule reads events in arrival order, up to 1,000 per transaction, and saves its position. Event order may differ from arrival order.
- An open case takes every later match for its asset. A unique index allows one open case per asset and rule.
- A new burst within seven days of closure reopens the case. Later bursts open a new one. Events from before the closure do not count.
- Only events from the last 24 hours with unexpired evidence count.

Evidence between revisions waits in case_inbox, with row security and one row per case and evidence item. It is not written to case_evidence early, because those links belong to a fixed revision.

A revision holds at most 100 evidence items, the limit of one read. Kinds take turns and the newest come first, so a single success stays visible among thousands of failures. The omitted field in status() counts matches left out. After a flood it is a lower bound.

## When to create a revision

Creating a revision for every event would keep replacing the investigation in progress. Evidence waits instead, and one new revision takes the whole batch.

| Condition | Action |
| --- | --- |
| New evidence, no root task running | Create a revision after the batching delay |
| New evidence, root task running | Wait until the task ends or its deadline passes |
| Proposal awaiting a decision | Wait, unless the reviewer requests more evidence |
| Evidence withdrawn or found to be wrong | Cancel the running task tree, then create a revision without it |
| Automatic revision limit reached | Wait for a reviewer |

The deadline is at most 300 seconds, the lifetime of a grant, so waiting is bounded. The default batching delay is 30 seconds. A rule starts at most 10 revisions per case by itself. Each has a new budget, so this also bounds spending until a person calls reinvestigate(). At most one root task per case may be active.

If a revision is created while work is running, the runtime behaves as follows:

- A started root task and its children finish on their pinned revision. Retries keep that revision.
- A queued root task that has not started is canceled. New root work needs the latest revision.
- Superseded work can still read its pinned evidence and save a case.route checkpoint. Other write tools are refused.
- The database rejects an authorization for a proposal from an older revision. Generate a new proposal instead.

## Transactions

Lock the work row first in each transaction and recheck the caller's permission.

1. **Correlate.** Open, reopen or attach, and save the scan position together. Repeating it changes nothing.
2. **Snapshot.** Insert the next revision and its case_evidence links, then mark the waiting rows as taken.
3. **Admit.** Insert the C0 task and session, issue the grant with resource IDs from that revision and enqueue, all together. If policy refuses, nothing remains except the revision and an audit record. Later ticks try again. The job key is the case reference and version, and its unique constraint prevents a second task.
4. **Collect.** When the root ends or its deadline passes, move the case to review. Then create the next revision if evidence is waiting.
5. **Close.** Require the review state, the version the reviewer saw, no active task, no undecided proposal, no unresolved effect and no waiting evidence. Record the reviewer.

Refused reviewer actions are also audited. Shared budgets are per revision and cannot be refilled.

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

The service handles open, investigating, review and closed. The other states wait for the executor. Policy also accepts the older value active. New code should use the names above. A failed investigation moves to review with its gaps. It is never closed automatically.

## Tested behavior

- Concurrent and repeated delivery gives one case, one link per evidence item and one task.
- Continuous events during an investigation do not interrupt it. Exactly one new revision follows with all waiting evidence.
- A crash during admission leaves no partial task. The next tick creates one runnable C0 task.
- Withdrawing evidence cancels the running tree and removes the item from the next revision.
- A benign control below the threshold opens no case.
- Another tenant, a service posing as a reviewer, a stale version and closure with active work, an open proposal or an unresolved effect are refused.

Correlating a backlog of 100,000 synthetic events took at most 0.4 seconds per transaction on one local PostgreSQL 16. This is not a capacity claim. The tenant lock is held for that time, so safety checks wait during a flood.

## Not built

- A scheduler process, operator API and reviewer interface. A host must call the service.
- Closure of verified remediation. close() records a benign result only, because the executor and P3 do not exist.
- Changes of scope, owner or asset membership. A case covers one fixed asset. Use policy.stop for urgent changes.
- Rules for findings or other event sources.
- Removal of old case data. Retention still needs an operator process.

[#133](https://github.com/himanshu231204/mutex-ai/issues/133) tracks the scheduler process. The other follow-ups have no GitHub issues yet.

## Recovery

To stop automatic work, stop calling tick(). Running tasks finish or reach their deadlines. Migrations 006 and 007 are append-only. Earlier runtime versions do not use their tables and indexes, but their migrate and seed commands reject the newer ledger. Repair problems with a new migration instead of editing the applied one. Restore the database as a unit, because scan positions refer to event numbers.

## Open decisions

- Who owns correlation rules, and which thresholds suit the pilot service.
- Batching delay for each severity.
- A spending limit per case or tenant that new revisions cannot reset.
