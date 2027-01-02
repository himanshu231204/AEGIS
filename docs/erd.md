# mutex-ai entity relationships

[Database guide](database.md) · [Agent registry](agent-registry.json)

Every table except tenants references tenants.id through tenant_id. Every arrow below uses the same tenant on both ends. Labels identify child columns. Repeated entities connect diagrams. The SQL adds composite constraints to bind related rows such as parent task and caller. A circle means optional, a bar means one and a fork means many.

## Identity and access

```mermaid
erDiagram
    tenants ||--o{ principals : tenant_id
    principals ||--o{ memberships : "principal"
    roles ||--o{ memberships : "role"
```

## Registry and work

```mermaid
erDiagram
    agents ||--o{ tool_grants : "agent"
    agents ||--o{ routes : "caller"
    agents ||--o{ routes : "receiver"
    principals ||--o{ work : "owner"
    work ||--o{ revisions : "scope"
```

## Delegation

```mermaid
erDiagram
    routes |o--o{ tasks : "caller and receiver"
    revisions ||--o{ tasks : "rev"
    agents ||--o{ tasks : "receiver"
    agents |o--o{ tasks : "caller"
    tasks |o--o{ tasks : "parent"
    principals ||--o{ tasks : "initiator"
    tasks ||--o{ messages : "task"
    tasks ||--o{ task_history : "task"
    tasks ||--o{ artifacts : "task"
```

## Memory and execution

```mermaid
erDiagram
    tasks ||--o| sessions : "task"
    agents ||--o{ sessions : "agent"
    sessions ||--o{ session_events : "session"
    sessions ||--o{ memory : "session"
    principals ||--o{ knowledge : "published_by"
    tasks ||--o{ tool_calls : "task"
    agents ||--o{ tool_calls : "agent"
```

## Reliability

```mermaid
erDiagram
    revisions |o--o{ outbox : "rev"
    principals ||--o{ audit : "actor"
    tasks |o--o{ audit : "task"
```

## Inventory and evidence

```mermaid
erDiagram
    principals ||--o{ assets : "owner"
    assets ||--o{ coverage : "asset"
    sources ||--o{ coverage : "source"
    sources ||--o{ events : "source"
    assets ||--o{ events : "asset"
    events ||--o{ evidence : "event"
    sources ||--o{ findings : "source"
    assets ||--o{ findings : "asset"
```

## Investigations

```mermaid
erDiagram
    work ||--o| cases : "scope"
    cases ||--o| case_control : "scope"
    assets ||--o{ case_control : "asset"
    case_control ||--o{ case_inbox : "scope"
    evidence ||--o{ case_inbox : "evidence_id"
    revisions |o--o{ case_inbox : "rev"
    cases ||--o{ case_findings : "scope"
    findings ||--o{ case_findings : "finding"
    revisions ||--o{ case_evidence : "rev"
    evidence ||--o{ case_evidence : "evidence_id"
    tasks ||--o{ assessments : "task"
    artifacts ||--o| assessments : "artifact"
```

## Change control

```mermaid
erDiagram
    revisions ||--o{ proposals : "rev"
    assets ||--o{ proposals : "asset"
    policies ||--o{ proposals : "policy"
    principals ||--o{ proposals : "requester"
    tasks ||--o{ proposals : "task"
    proposals ||--o{ approvals : "proposal"
    principals ||--o{ approvals : "requester"
    principals ||--o{ approvals : "reviewer"
    proposals ||--o| authorizations : "proposal"
    approvals |o--o{ authorizations : "approval"
    authorizations ||--o| actions : "authorization_id"
    actions |o--o{ actions : "rollback_of"
    actions ||--o{ verifications : "action"
    tasks ||--o| verifications : "task"
    verifications ||--o{ verification_evidence : "verification"
    evidence ||--o{ verification_evidence : "evidence_id"
```

## Transfer

```mermaid
erDiagram
    revisions ||--o{ exports : "rev"
    principals |o--o{ exports : "released_by"
    exports ||--o| verdict_imports : "export_id"
```

## Lab only

```mermaid
erDiagram
    suites ||--o{ fixtures : "suite"
    work ||--o| runs : "scope"
    suites ||--o{ runs : "suite"
    runs ||--o{ traces : "run"
    suites ||--o{ traces : "suite"
    fixtures ||--o{ traces : "fixture"
    traces ||--o{ scores : "trace"
    tasks ||--o{ scores : "task"
    runs ||--o| verdicts : "run"
```
