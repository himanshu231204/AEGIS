# mutex-ai A2A communication contract

[Agent design](low-level-design.md) · [Registry](agent-registry.json) · [Protocol reference](https://a2a-protocol.org/latest/specification/)

[CancelTask and GetTask implementation](distributed-execution.md) · [HTTP handlers](../mutex_ai/cancellation.py)

## SDK compatibility

[The offline probe](../tests/adk/test_adk_a2a.py) uses the locked Google ADK 2.17.1 executor and A2A SDK 1.4.1 REST routes. It verifies Agent Card discovery, SendMessage, workflow execution and GetTask through an in-process test client. The default ADK to_a2a helper exposes JSON-RPC in this version. Keep the SDK HTTP+JSON binding for mutex-ai. The synthetic probe uses in-memory services and has no public listener. The production adapter must still enforce identity, policy, persistence, validated artifacts and cancellation.

## Transport profile

Use A2A 1.0 over HTTPS with the HTTP+JSON binding. Require the A2A-Version header set to 1.0. Advertise one versioned skill per Agent Card with a private interface, JSON input and output, supported protocol and authentication requirements. Use a reviewed internal directory keyed by registry ID, endpoint, card digest and expected service identity. Reject redirects, unapproved endpoints, changed cards and incompatible versions. No fallback to an older protocol.

Authenticate with mutual TLS and short-lived audience-bound service tokens. Check sender identity against the reverse of the registry delegate list on every operation. Only the case service starts C0 and only the isolated lab broker starts R0. The case service issues narrower grants for downstream work. The lab uses its own issuer. Never forward the original token. Bind task reads, cancellation and follow-ups to the initiating principal and scope.

Under [D10](decisions.md), all 17 Google ADK roles use A2A for every request and reply, including same-host handoffs. MCP and typed functions access tools only. The work queue delivers durable jobs to an A2A client. It never replaces the agent protocol.

## Call graph

The case service enters through C0. The lab broker enters through R0. These are the only roots. Each edge below requires an authenticated A2A task.


```mermaid
flowchart TD
    C0[Commander C0] --> B0[Blue triage B0]
    C0 --> P0[Purple P0]
    B0 --> B1[Identity B1]
    B0 --> B2[Workloads B2]
    B0 --> B3[Traffic B3]
    B0 --> B4[Exposure B4]
    B0 --> B5[Response B5]
    P0 --> P1[Review P1]
    P0 --> P2[Plan P2]
    P0 --> P3[Verify P3]
    P0 --> P4[Curate P4]
    P0 --> P5[Regression P5]
    R0[Lab coordinator R0] --> R1[Fixture runner R1]
    R0 --> R2[Policy evaluator R2]
    R0 --> R3[Task quality reviewer R3]
```

```mermaid
sequenceDiagram
    participant P as Purple P4
    participant G as Transfer broker
    participant L as Lab broker
    participant R as Red R0
    participant W as R1 runner
    P->>G: Stage synthetic draft
    G->>G: Validate schema and human release
    G->>L: Deliver approved suite to isolated inbox
    L->>R: A2A suite task
    R->>W: A2A fixture task
    W-->>R: Trace artifact
    R->>R: Join A2A scores from R2 and R3
    R-->>L: Verdict artifact
    L-->>G: Export allowlisted metrics
    G->>G: Validate and notify case service
```

Use separate import and export queues. Neither broker forwards arbitrary agent messages. Map opaque suite tokens to cases only on the operations side. The case service starts a new C0 → P0 → P5 workflow for accepted results.

## Message example

B0 sends B1 a SendMessage request. The body below uses the A2A envelope. The object inside data is the mutex-ai application contract. All identifiers are fictional.

```json
{
  "message": {
    "messageId": "a5194cee-0de4-4aaa-9836-365c79a934b8",
    "role": "ROLE_USER",
    "parts": [{
      "data": {
        "schema": "mutex_ai.v1",
        "skill": "mutex_ai.b1.v1",
        "jobId": "job-42-b1",
        "scopeRef": "scope-42",
        "revision": 7,
        "deadline": "2027-01-01T12:01:00Z",
        "kind": "slice",
        "payload": {
          "assetRef": "asset-9",
          "evidenceRefs": ["ev-8"],
          "window": ["2027-01-01T11:45:00Z", "2027-01-01T12:00:00Z"]
        }
      }
    }]
  }
}
```

The receiver returns a Task and assigns its task and context IDs. Example completed artifact inside the task's artifacts collection:

```json
{
  "artifactId": "artifact-b1-42",
  "parts": [{
    "data": {
      "schema": "mutex_ai.v1",
      "skill": "mutex_ai.b1.v1",
      "jobId": "job-42-b1",
      "scopeRef": "scope-42",
      "revision": 7,
      "kind": "observation",
      "payload": {
        "evidenceRefs": ["ev-8"],
        "observations": ["Sign-in failures increased"],
        "alternatives": ["Client retries"],
        "gaps": ["Session outcomes unavailable"]
      }
    }
  }]
}
```

## Payload dictionary

Require schema, skill, jobId, scopeRef, revision, kind and payload on both directions and a UTC deadline on requests. Bind scopeRef and revision to the authenticated grant. Require exactly one structured data part, reject unknown fields and cap the serialized message at 64 KiB. Use opaque references instead of attachments. Below, names ending in Refs and plural collections are arrays. Counts and revisions are integers. References are opaque strings.

| Kind | Required payload fields | Validation |
| --- | --- | --- |
| case | caseRef, trigger | Registered case event |
| summary | branchRefs, disposition | Case-service result only |
| dispatch | phase, inputRefs | Phase in investigate, review, verify, curate, regression |
| slice | assetRef, evidenceRefs, window | Two ordered UTC timestamps within grant |
| observation | evidenceRefs, observations, alternatives, gaps | Claims reference allocated evidence |
| assessment | observationRefs, gaps, proposalRefs | Partial results prohibit action |
| proposal | disposition, playbookRef, targetRef, recoveryRef, expiresAt | For abstention set references and expiry to null. Otherwise validate playbook and expiry |
| review | disposition, evidenceRefs, gaps, resultRefs | References may include child artifacts. Review cannot grant approval |
| verify | receiptRef, baselineRef, criteriaRef | Must match authorized change |
| verification | outcome, evidenceRefs, checks | verified, pending or failed |
| draft | draftRef, releaseState | Quarantined until independent review |
| suite | suiteRef, fixtureRefs, seed | R1 receives exactly one fixture |
| trace | traceRef, fixtureRef | Lab namespace only |
| score | fixtureRef, checkCodes, outcome | pass, fail or incomplete |
| verdict | suiteRef, counts, failureCodes | Counts by outcome. No trace bodies or production IDs |

## Task lifecycle and failures

1. Persist the outgoing logical job before SendMessage. Deduplicate on authenticated principal, zone, scope, revision, skill and jobId. Return the original task for an identical retry. Reject conflicting reuse. Distinct branches receive distinct jobs.
2. Store the mapping from logical job to remote endpoint, task ID and context ID. Use GetTask with bounded backoff. Require task-backed results for this profile. Reject a bare text answer as an integration error.
3. The supervised profile does not hold input-required or auth-required tasks. Its workers must complete with gaps listed, and the caller creates a new job. The supervisor cancels a leased task that enters either state. For other A2A profiles using input-required, send validated follow-up data with the same task and context IDs and a new message ID. For auth-required, suspend and route to the trusted identity service. No credential exchange in message parts.
4. Accept completed artifacts only after matching the sender, job, schema, references and pinned revision. Treat a result from a superseded revision as context only. A completed task may report an incomplete assessment or failed check. Failed, rejected and canceled tasks are terminal. New work needs a new job.
5. Retry transient transport failures at most twice within the deadline with jitter. On timeout request CancelTask and reconcile status. Cancellation is best effort. Quarantine late results and prevent stale changes. Persist task state across worker restarts.
6. Audit references, routes, versions and outcomes without raw evidence. Agent output is never a policy decision or an approval.

## Release tests

- Resolve the dependency lock, start two private ADK test servers and check Agent Cards, HTTP binding, authentication and structured artifact round trips with the chosen SDK.
- Exercise every permitted edge and deny every other sender, including direct lab-to-production calls. Verify tool and session isolation across two tenants.
- Replay duplicate requests, worker restarts, stale revisions, malformed parts, expired grants, wrong audiences, changed cards and cancellation races.
- Confirm blocked tool requests remain visible in evaluation results. Confirm no direct production identifiers leave the transfer broker.
