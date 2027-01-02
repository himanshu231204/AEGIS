# mutex-ai Integration Platform — low-level design

**Proposed, unimplemented contracts.** The [HLD](integration-platform-hld.md) defines the scope and deployment architecture. Existing [agent API/MCP contracts](api.md), [A2A profile](a2a.md), [case service](case-service.md), [connector manager](connector-manager.md), [policy](policy.md), [supervisor](supervisor.md) and [database](database.md) remain authoritative for internal behavior. Do not implement a second agent runtime, use public REST for peer delegation, or broaden any permission to satisfy an example. No example here authorizes connection to a live target.

## Contract scope

Version 1 is the smallest slice that supports the first read-only identity source. Only this slice is a proposed implementation contract.

| Scope | Contents |
| --- | --- |
| v1 contract | Capabilities, assets, connector types, integrations, validation and review, events, intake receipts, coverage, identity investigations and audit reads |
| Direction only | Finding and release imports, case reviews, destinations, subscriptions, outbound delivery, exports, provider adapters, external A2A and MCP, Helm |

Direction-only entries record intent and known constraints. Each needs its own reviewed contract and migration before implementation. Do not create their tables, routes or permissions in the v1 migration.

## 1. Proposed modules and interfaces

Keep the existing runtime modules and packaging intact until compatibility tests pass. Proposed directories under the Python package (not present yet):

```text
mutex_ai/
    integration/
        api/            # public FastAPI routers, Pydantic DTOs, problem mapping
        identity.py     # verified principal/tenant context and external-token boundary
        registry.py     # descriptors, lifecycle, config version, approvals
        intake.py       # validate/classify/normalize, commit receipt
        adapters/       # versioned reviewed implementations; no dynamic code
        scheduler.py    # bounded read-only poll leases and checkpoints
        projection.py   # redacted case, finding and coverage views
        delivery.py     # transactional outbox, signed notification dispatcher
        external_a2a.py # narrow case-admission facade
        external_mcp.py # narrow read facade, optional case request
        settings.py     # independent validated integration configuration

mutex_ai_client/        # separate distribution: typed sync/async HTTP client and CLI
```

The client ships as the distribution mutex-ai-client with its own import package, mutex_ai_client. It cannot be mutex_ai.client, because the runtime distribution already owns the regular package mutex_ai and two distributions must not install into it. The client never imports the runtime or opens a database connection.

Begin with a single versioned contract and generate a separate public OpenAPI document from strict Pydantic v2 DTOs; the existing operations/lab OpenAPI and MCP exports must not change. Prefer verified installed SDKs for supported protocol bindings. Keep Python packaging backward compatible: current import is mutex_ai, current CLI only has check/init/migrate/status/seed. Keep customer commands in the client distribution, so customers do not install the runtime. Review names and package metadata before publishing any SDK. Do not add new packages, entry points, migrations or dependencies in this design PR.

Every request carries a server-created PrincipalContext(tenant_id, principal_id, audience, allowed_capabilities, expiry, trace_id); membership/revocation is checked in the owning tenant transaction. [Section 5](#transactions-and-locks) defines the write and read transactions. Application services accept structured request DTOs plus this context, not bearer tokens or unconstrained dictionaries. Storage transactions use composite tenant keys and the existing policy helpers. Models never implement ingestion or authorization.

## 2. Public REST contract

1. Base prefix /v1, HTTPS only and authenticated even in private networks. Negotiate JSON. OpenAPI operation IDs are stable. The internal endpoint /internal/v1/agents/ID/invoke is not part of this API.
2. Requests use snake_case. Responses use UTC RFC 3339 timestamps and opaque IDs.
3. Validation is strict: reject unknown fields, and use finite enums, bounded arrays and strings and timezone-aware times. Accept no raw bytes or arbitrary destination URLs.
4. A tenant is never client-selected authority. Resolve path IDs within the authenticated tenant. A wrong-tenant reference returns a non-disclosing 404.
5. Every list uses an opaque signed cursor tied to query, tenant and principal, with default limit 50, maximum 100 and stable (created_at,id) order. There are no unbounded exports.
6. Define API and model version compatibility and deprecation windows before GA.

### Version 1 routes

| Method/path | Request | Response / status | Required proposed capability |
| --- | --- | --- | --- |
| GET /v1/capabilities | — | ApiCapabilities, 200 | api.read |
| POST /v1/assets | AssetCreate | AssetView, 201 | asset.enroll |
| GET /v1/assets | cursor, status | Page[AssetView], 200 | asset.read |
| GET /v1/assets/{id} | — | AssetView, 200 | asset.read |
| GET /v1/connector-types | — | Page[ConnectorType], 200 | integration.read |
| POST /v1/integrations | IntegrationCreate | IntegrationView, 201 (inactive, first draft revision) | integration.manage |
| GET /v1/integrations | cursor, status | Page[IntegrationView], 200 | integration.read |
| GET /v1/integrations/{id} | — | IntegrationView, 200 | integration.read |
| PUT /v1/integrations/{id}/configuration | ConfigRevisionCreate, If-Match | IntegrationView, 200 (new draft revision) | integration.manage |
| POST /v1/integrations/{id}/validate | RevisionRef | ValidationReceipt, 202 | integration.manage |
| GET /v1/validations/{id} | — | ValidationReceipt, 200 | integration.read |
| POST /v1/integrations/{id}/approve | ReviewDecision | ReviewReceipt, 201 | integration.review (human) |
| POST /v1/integrations/{id}/enable | RevisionRef, If-Match | IntegrationView, 200 | integration.manage |
| POST /v1/integrations/{id}/pause | ReasonCode, If-Match | IntegrationView, 200 | integration.manage |
| POST /v1/integrations/{id}/revoke | ReasonCode, If-Match | IntegrationView, 200 | integration.revoke |
| POST /v1/events | EventBatch | IntakeReceipt, 201 committed; 200 identical retry | event.ingest:source_id |
| GET /v1/intake-receipts/{id} | — | IntakeReceipt, 200 | integration.read or own source |
| GET /v1/coverage | asset_id, cursor | Page[CoverageView], 200 | coverage.read |
| POST /v1/investigations | InvestigationRequest | InvestigationView, 202 | case.request |
| GET /v1/investigations | cursor, state | Page[InvestigationView], 200 | case.read |
| GET /v1/investigations/{id} | — | InvestigationView, 200 | case.read |
| POST /v1/investigations/{id}/cancel | ReasonCode | InvestigationView, 200 | case.cancel (own request) |
| GET /v1/audit | bounded time window, cursor | Page[AuditView], 200 | audit.read |

### Direction-only routes

| Method/path | Request | Response / status | Required proposed capability |
| --- | --- | --- | --- |
| POST /v1/webhooks/{source_id} | provider payload | IntakeReceipt, 201 committed; 200 identical retry | event.ingest:source_id |
| POST /v1/findings/import | FindingBatch | IntakeReceipt, 201 committed; 200 identical retry | finding.ingest:source_id |
| POST /v1/receipts/import | ReleaseReceiptBatch | IntakeReceipt, 201 committed; 200 identical retry | release.ingest:source_id |
| GET /v1/findings | cursor, severity, asset_id | Page[FindingView], 200 | finding.read |
| GET /v1/findings/{id} | — | FindingView, 200 | finding.read |
| POST /v1/case-reviews | ReviewDecision | ReviewReceipt, 201 | case.review (human) |
| GET /v1/destinations | cursor | Page[DestinationView], 200 | delivery.read |
| POST /v1/subscriptions | SubscriptionCreate | SubscriptionView, 201 (inactive, first draft revision) | delivery.manage |
| GET /v1/subscriptions | cursor, status | Page[SubscriptionView], 200 | delivery.read |
| GET /v1/subscriptions/{id} | — | SubscriptionView, 200 | delivery.read |
| POST /v1/subscriptions/{id}/approve | ReviewDecision | ReviewReceipt, 201 | delivery.review (human) |
| POST /v1/subscriptions/{id}/enable | RevisionRef, If-Match | SubscriptionView, 200 | delivery.manage |
| POST /v1/subscriptions/{id}/pause | ReasonCode, If-Match | SubscriptionView, 200 | delivery.manage |
| POST /v1/subscriptions/{id}/revoke | ReasonCode, If-Match | SubscriptionView, 200 | delivery.manage |
| POST /v1/exports | ExportRequest, Idempotency-Key | ExportView, 202 | export.request |
| GET /v1/exports/{id} | — | ExportView, 200 | export.read |
| GET /v1/exports/{id}/content | — | Scoped bounded report, 200 | export.read |

### Permission rules

1. The capabilities above are **proposed external permissions**, not runtime grants or implemented roles. Map them explicitly in a reviewed policy migration. Never mint agent or tool JWTs from a public token.
2. Every capability also intersects tenant, source or asset allowlist and data classification.
3. Only a verified human who did not propose the configuration may approve it, and only for the exact revision and digest. No review endpoint can execute an action.
4. GET /v1/capabilities lists only enabled routes and intents. Omit direction-only routes until each is qualified.
5. An inbound webhook uses the same intake transaction and ingestion permission as POST /v1/events. Its token or signature resolves to exactly one enrolled source.
6. No route creates a destination. Only the [operator procedure](#destination-enrollment) does, so a public token cannot introduce a new egress target. A subscription references an approved destination and never a URL.

### DTO dictionary

| DTO | Required fields and validation |
| --- | --- |
| AssetCreate | external_key (1–128), owner_id (existing tenant principal), criticality (low/medium/high/critical); authorized administrator only |
| AssetView | id, external_key, owner_id, criticality, version, created_at; filter by caller scope |
| ConnectorType | type_id, version, config_schema_digest, supported_event_versions, direction, ordering (sequenced/delivery), capabilities, data_classes, qualification (synthetic_only/staging_qualified/qualified scope) |
| IntegrationCreate | connector_type, connector_version, name, source_key, asset_refs (1–100 approved), config (descriptor-specific object), credential_ref (opaque), retention_policy_ref, freshness_seconds (approved bounded value); reject credentials and arbitrary URLs in config |
| ConfigRevisionCreate | expected_version, typed config, source binding, approved destination/secret references; changing scope invalidates prior approval |
| RevisionRef / ReasonCode | revision_id + digest for enable/validate; fixed reason enum for pause/revoke/cancel; optional reviewed bounded note excluded from model |
| IntegrationView | id, version, source_id, lifecycle_state (inactive/enabled/paused/revoked), state_reason, active_revision (nullable), pending_revision (nullable), health_state, coverage_summary, created_at, updated_at; each revision entry has revision_id, config_digest, review_state and approval_expires_at; no secret values |
| ValidationReceipt | validation_id, revision_id, digest, status (pending/passed/failed), fixed check codes, completed_at (nullable); no provider raw errors |
| ReviewReceipt | review_id, subject_ref, revision, digest, decision, reviewer_ref, reviewed_at, expires_at (configuration reviews only); scope is the reviewed configuration or case revision only |
| EventBatch | schema_version, source_id, exactly one of sequence or delivery_id as the source's [ordering mode](#ordering-modes) requires, heartbeat (UTC), events (0–100, max 256 KiB entire body); each event has source_event_id, asset_id, observed_at, kind, typed data |
| FindingBatch | direction only; same envelope; items include provider_finding_id, asset_id, build_ref, severity enum, observed_at, state, optional approved advisory refs; no raw code or credentials |
| ReleaseReceiptBatch | direction only; same envelope; receipt_id, asset_id, release_ref, artifact_digest, observed_at, status and sanitized health summary; a receipt never grants authorization |
| IntakeReceipt | receipt_id, source_id, sequence or delivery_id, input_digest, accepted_count, duplicate_count, evidence_refs (events only), committed_at; no raw event |
| CoverageView | asset_ref, source_ref, expected_interval_s, last_heartbeat (nullable), last_observed_at (nullable), freshness (uncovered/unknown/fresh/stale/unavailable), gap_detection (sequence/none), error_code (nullable); an uncovered asset has no source, so every field except asset_ref and freshness is null; fresh never means "secure" |
| InvestigationRequest | asset_id, evidence_refs (1–100 unexpired references from identity events on that asset), intent enum (v1: review_identity only), wait_s (longest wait for admission, bounded by policy), Idempotency-Key header; no command, role, free-form target or grants |
| InvestigationView | investigation_id, case_ref (nullable), revision (nullable), status (queued/admitted/running/review_required/completed/failed/cancelled, [derived as defined](#public-status)), task_ref (opaque public reference if admitted), result_ref, gap_codes, trace_id, timestamps; redact internal session IDs |
| FindingView | direction only; id, asset_ref, source_ref, severity, observed_at, state, reviewed. Category, confidence, evidence_refs and proposed_fix_ref have no columns today and need the findings migration |
| ReviewDecision | subject_ref, subject_type (integration_revision/subscription_revision/case_revision), expected_revision, digest, decision enum, reason_code; configuration decisions are approve or reject, and case decisions also allow request_evidence; verified human identity outside body |
| DestinationView | destination_ref, type, display name, data_class_limit, state; no endpoint address or credential |
| SubscriptionCreate | destination_ref (enrolled), event_types allowlist, asset_refs, max_data_class; no callback address supplied by untrusted event |
| SubscriptionView | id, version, lifecycle_state, active_revision and pending_revision (as in IntegrationView), destination_ref, delivery_health, created_at; no URL credential or signer key |
| ExportRequest | format (json/sarif), reviewed finding_refs (1–100), optional case revision reference; scope and format constraints checked; no arbitrary query or paths |
| ExportView | export_id, format (json/sarif), status, digest, expires_at, scoped authenticated retrieval reference; no public presigned unrestricted URL |
| ApiCapabilities | api_version, supported connector/event schema versions, enabled endpoints/intents, maximum limits, qualification flags |
| AuditView | receipt_id, event_code, actor_ref, asset_or_case_ref, decision, occurred_at, trace_id; redacted according to role |

Illustrative synthetic request for a sequenced source (not runnable with 0.1.0a1):

```json
{
  "schema_version": "mutex_ai.ingest.v1",
  "source_id": "20000000-0000-4000-8000-000000000002",
  "sequence": 1,
  "heartbeat": "2027-01-02T10:00:00Z",
  "events": [
    {
      "source_event_id": "fictional-1",
      "asset_id": "30000000-0000-4000-8000-000000000003",
      "observed_at": "2027-01-02T09:59:50Z",
      "kind": "signin.failure",
      "data": {"outcome": "failure"}
    }
  ]
}
```

### Errors, concurrency and retries

Use RFC 9457 [problem details](https://www.rfc-editor.org/rfc/rfc9457.html) with type (stable URI in project namespace), title, status, safe detail, request_id, error_code and retryable boolean. Never expose Pydantic input values, SQL, tokens, stack traces or other tenants.

| Status | Meaning |
| --- | --- |
| 400 / 415 / 422 | Malformed JSON / unsupported encoding or media / well-formed but invalid schema |
| 401 / 403 | Missing or invalid identity / authenticated but forbidden capability |
| 404 | Unknown or out-of-scope reference |
| 409 | Conflicting sequence, delivery ID or digest, lifecycle conflict or idempotency key reuse |
| 412 / 413 | Stale If-Match / oversized body |
| 429 | Rate quota, with Retry-After |
| 503 | Policy, audit or database unavailable, or the tenant lock timed out. Retryable, with Retry-After |

1. 202 acknowledges durable asynchronous intent, not completed work. Return an opaque Location for a new resource.
2. Intake routes use the sequence or delivery ID as their idempotency identity and take no Idempotency-Key.
3. Every other mutating command requires an Idempotency-Key scoped to tenant, principal and operation. The same key and canonical request digest returns the original committed response. A different digest returns 409.
4. Retain keys for at least the approved retry horizon (proposed default 24 hours). Store a response reference, not sensitive JSON.
5. Reauthorize every lookup and replay. Never return a stored receipt after access is revoked.
6. Conditional updates use an ETag derived from the monotonic version.

## 3. Connector extension contract

Define a reviewed ConnectorDescriptor with pinned type/version, direction, Pydantic config/envelope schemas, schema digest, supported asset/event types, ordering mode, permission-profile identifier, credential-reference kind, permitted egress aliases, declared cost limits, heartbeat and qualification status. Static allowlisted registry maintained by project operators; no package installation or code execution selected by an event/model. Per-provider adapters contain no agent or model call. Example conceptual protocols (type declarations, not an implementation):

```python
class ConnectorAdapter(Protocol):
    descriptor: ConnectorDescriptor

    async def validate_config(self, config: ApprovedConfig) -> ValidationReceipt: ...
    async def health(self, context: ConnectorContext) -> HealthObservation: ...
    async def poll(self, context: ConnectorContext, cursor: Cursor | None) -> SourcePage: ...
    def normalize(self, page: SourcePage) -> NormalizedBatch: ...
```

Push adapters use verify/parse/normalize without poll. All adapters receive a constrained read capability from a credential broker, known endpoint aliases and bounded cursor, time, request and byte budgets, tenant/source binding, version and lease context. No raw database/session handle, unrestricted network client or general-purpose shell. Credential broker resolves scoped identity only inside worker; rotation changes credential epoch, not source identity. Connectors return typed observations and stable provider IDs with timestamps; canonical ingress schema is smaller than provider schema. Store raw evidence only under a separately approved retention policy outside model context, with opaque evidence refs. Initial release stores normalized metadata only. Failed normalization returns fixed reasons and source health, never an untrusted payload in logs. Adapters are evaluated using synthetic recorded fixture data, not production endpoints.

### Lifecycle

Review state belongs to a configuration revision. Lifecycle state belongs to the integration. They are separate so that an enabled integration can keep running while a new revision awaits review. Subscriptions follow the same two models.

Revision review state, derived from the immutable revision and its validation and review rows:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> validating
    validating --> failed
    failed --> validating: rerun
    validating --> validated
    validated --> approved: independent review
    validated --> rejected
    approved --> expired: review expires
    expired --> approved: new independent review
```

Integration lifecycle state:

```mermaid
stateDiagram-v2
    [*] --> inactive
    inactive --> enabled: approved revision + gate
    enabled --> enabled: activate newer approved revision
    enabled --> paused: operator, health policy or expired approval
    paused --> enabled: unexpired approved revision + gate
    inactive --> revoked
    enabled --> revoked
    paused --> revoked
    revoked --> [*]
```

1. Each integration binds exactly one enrolled source. A source may cover several approved assets only when its adapter and coverage policy support that. Legacy signed-file v1 is one source per asset. Group integrations in the UI, not as alternate identities.
2. A configuration change creates an immutable draft revision. A body is never edited. Correcting it creates another revision, and only the newest unactivated revision can be activated.
3. The active revision stays pinned until one transaction rechecks the new revision's digest, validation and unexpired approval, switches active_revision_id and increments the fence epoch.
4. Every approval has an expiry. When the active revision's approval expires, pause the integration with reason approval_expired, increment the fence epoch and show its coverage as unavailable. Alert the owner before expiry. Intake also checks expiry itself, so a late scheduler cannot extend an approval.
5. Pause and revoke fence earlier leases immediately. A revoked integration cannot be re-enabled. Re-enrollment creates a new source identity and an independently reviewed binding.
6. Health (unknown, healthy, degraded, stale, unavailable) is separate from lifecycle. A successful validation or heartbeat does not prove that no vulnerabilities exist.
7. Each activation requires a qualification gate for the exact connector, schema, environment and scope. The default is synthetic only.

## 4. Ingestion, scheduling and notifications

### Ordering modes

A connector descriptor fixes one ordering mode for its source. A client cannot choose it. All intake routes of a source share the same identity space.

| Mode | Used by | Batch identity | Missing data |
| --- | --- | --- | --- |
| sequenced | Signed file, pull workers and relays that control their own counter | sequence, starting at 1 and increasing by one | A gap is rejected and the cursor does not move. Hold the batch, correct it and retry the expected sequence |
| delivery | Webhooks, CI jobs and other senders that cannot coordinate a counter | delivery_id, hashed and unique per source | A gap cannot be detected. Report gap_detection none and reconcile with a later pull where the provider allows it |

Rules for delivery mode:

1. Take the ID from the provider's signed delivery header or, for CI, from the verified run identity plus a batch index. Never generate one on receipt, because a retry would then look new.
2. Deliveries may arrive late, out of order or in parallel. Correlation already reads events by arrival order.
3. Reject a delivery whose signed timestamp is outside the accepted age. Keep delivery receipts longer than that age, so an expired record cannot make a replay look new.
4. A bad or conflicting delivery affects only itself. Record it in intake_rejections with its digest and fixed reason code, never its payload, and continue with other deliveries. Alert the owner on repeated rejections.
5. Move the coverage heartbeat forward only, using the signed timestamp or, without one, the database time of a new delivery. A quiet sender becomes stale. Do not infer health from silence.

### Atomic ingestion

1. **Verify.** Check the source token or signature, content type and decompression and size limits before parsing. For signed webhooks verify the original bytes, timestamp and nonce before JSON parsing, and select the key by enrolled source and key ID with a reviewed overlap during rotation. Keep the signed-file framing and limits of the [existing contract](connector-manager.md). Its digest covers the original bytes, not reserialized JSON.
2. **Normalize.** Bind the declared source and assets to server-side enrollment. Validate UTC times, schema, event kinds and bounded fields. Strip secrets, free text and unnecessary identifiers deterministically. Hash source IDs as the existing connector does. OCSF and CloudEvents mappings are versioned transforms at the edge, not trusted internal claims.
3. **Lock.** Open one short Policy.tx(). This takes the tenant advisory lock first. Then lock the source and checkpoint rows. Every writer of events must hold the tenant lock until commit. [Correlation](case-service.md#correlation) saves a position in events.seq, so a writer that locks only its source can commit an event behind that position and the event would never be read.
4. **Recheck.** Confirm permission, active revision, unexpired approval, lease or credential epoch and batch identity. The same identity and digest returns the stored receipt. A different digest is a conflict.
5. **Write.** Insert or reconcile events and evidence, coverage, intake receipt, cursor and audit together. A repeated external event ID must match its earlier normalized facts, or the batch rolls back. Record the fixed failure status and audit in a separate transaction if available.
6. **Acknowledge.** Reply only after commit. After a crash, look up the stable receipt. Replaying an acknowledged batch never refreshes the heartbeat. An empty batch is a heartbeat.

Retention cleanup never removes evidence needed by an active case or legal hold. No model call takes part in ingestion, authorization or retries. The case service finds new events by their position, so ingestion writes no separate correlation message.

### Evidence sources

In v1 only events create evidence. evidence.event is required and references events, and case snapshots, correlation and the identity reader all join through it. A finding or release receipt therefore cannot be cited in an investigation, and its import returns no evidence_refs.

Before enabling review_findings or review_release, a separate reviewed change must:

- Let evidence reference exactly one event, finding or release receipt, with tenant-qualified foreign keys.
- Update case snapshots and every evidence reader for the new kinds.
- Add trusted case rules for those kinds and confirm that the responsible roles already hold the needed read tools. Do not widen a grant to make an intent work.

### Investigation requests

The case service owns this flow. The gateway stores a request and never writes case, revision, task or grant rows. The case service needs one new step, run by tick() before it advances cases. It does not exist today.

1. **Store.** In one Policy.tx(), check case.request, the asset scope, and that every evidence reference is unexpired, belongs to that asset and has a kind that the mapped rule accepts. Then insert the request, its evidence links and the idempotency record. Return 202.
2. **Map.** Trusted deployment configuration maps an intent to one case rule. In v1 review_identity maps to signin-failures. A request skips that rule's threshold and nothing else. Using the same rule keeps one open case per asset and avoids a second investigation of the same events.
3. **Attach.** Under the tenant lock, recheck the requester's permission and the evidence, then apply the first matching row:

| Situation | Result |
| --- | --- |
| Any reference was withdrawn by a reviewer | Reject the request with evidence_withdrawn |
| Every reference is already in an admitted revision | Bind the request to the newest such revision. Start no new work |
| The case is open | Add the missing references to case_inbox. The normal batching, running-root and revision-limit rules decide when the next revision starts |
| The case is closed and no reference is newer than its closed position | Reject with case_closed. A request cannot reopen a decision using evidence that the reviewer already had |
| The case is closed within the reopen window and a reference is newer | Reopen it through the existing path with only the newer references |
| Otherwise | Open a case for the asset and rule with only the references newer than any closed position |

4. **Bind.** Bind the request to the first revision that contains its evidence. Until C0 is admitted, move the binding to any newer revision that contains it. If the 100-item limit leaves a reference out, report evidence_omitted.
5. **Admit.** C0 stays the only operations root and is admitted as the [case service](case-service.md) does now. A request never raises the revision limit or a budget of an open case. Reopening sets a new limit, as it does for correlation, and is possible only after a human closure. If the limit is reached, report revision_limit and wait for a reviewer.
6. **Expire.** A request not admitted within wait_s fails with admission_expired. wait_s does not change the C0 deadline, which is configured and at most 300 seconds.

Apply request quotas per principal and tenant. A case still covers one asset. Multi-asset cases need a separate design.

#### Public status

Derive status from the request, its bound revision and that revision's C0 task. Never store a second copy.

| Status | Condition, first match wins |
| --- | --- |
| cancelled | The requester cancelled |
| failed | The request was rejected or expired before admission |
| completed | A reviewer closed the case after the bound revision's task ended |
| review_required | The C0 task ended, for any outcome. Report investigation_failed or investigation_canceled as a gap code when it did not complete |
| running | The C0 task is working or waiting on input |
| admitted | The C0 task exists and has not started |
| queued | Anything else. Report admission_denied or revision_limit as a gap code when it applies |

An agent result never produces completed. Only a human closure does.

#### Cancellation

Cancelling withdraws one principal's own request. It is immediate, can be repeated safely and is not possible after completed or failed. It does not stop the C0 task, remove attached evidence or affect other requests, because the case may also serve correlation rules, reviewers or other requesters. A running task is already bounded by its deadline. Stopping work remains an operator action through the [supervisor](supervisor.md) or a policy stop.

### Pull scheduling

1. A worker claims a due enrolled source with a bounded row lock and lease. The fence epoch plus owner identifies the attempt. Use database time for expiry.
2. Refresh only the current lease. Never hold a transaction during a remote read.
3. Poll with a deadline, limited concurrency per tenant and source, and exponential backoff with jitter. Honor provider throttling.
4. Cursor, page limits and normalized event IDs give a durable resume. Advance the cursor only with a committed receipt and reject a stale lease at commit.
5. On pause or revoke, mark the source unavailable, prevent future claims, invalidate the epoch and close connections. A delayed result cannot commit.
6. Unknown gaps and overflows degrade coverage and notify an operator. Never silently mark a source fresh.

### Outbound delivery

Direction only.

1. A reviewed change to a service-owned record writes a notification intent in the same transaction. It references an immutable case revision and a minimal projection.
2. Fan out to authorized subscriptions. Each outbox row has one unique tenant, subscription, event and revision identity.
3. The dispatcher leases a row, then rechecks the destination and subscription approvals and their expiry, audience, tenant, revision, retention and delivery epoch.
4. It sends a JSON CloudEvents envelope with signed timestamp, attempt nonce and key ID. The stable event ID lets recipients deduplicate.
5. Egress uses approved HTTPS destinations, resolved and verified through a restricted proxy. Block redirects, unapproved addresses and ports and private metadata paths. Never follow a callback from a payload.
6. No notification includes approval grants, agent state or raw evidence.
7. A 2xx response acknowledges delivery. Ambiguous network errors retry with the same event ID. 429 and 5xx back off and honor Retry-After. Permanent errors go to the owner with redacted metadata. Proposed limits are 8 attempts over 24 hours and a bounded queue.
8. Never retry a prohibited or revoked destination. A replay needs independent review and keeps its logical ID.

Delivery confirmation does not prove an exactly-once external effect. Any future action goes through the [independent executor](distributed-execution.md), not this dispatcher.

#### Destination enrollment

An operator adds or changes a destination with a reviewed command that runs with a database operator identity, outside the public API. The command records an immutable destination revision with an endpoint alias, credential reference and data class limit. A second verified human approves the exact digest, with an expiry. Clients can list approved destinations but never see their addresses.

## 5. PostgreSQL design and state ownership

1. The current operations tables (assets, sources, coverage, events, evidence, findings, cases, work, revisions, tasks, audit and outbox) are the source of truth with their existing columns, keys and roles. Do not duplicate case or ADK sessions. There are no cross-zone database links.
2. Add new tables in append-only operations migrations, numbered after schema review. Each has primary key (tenant_id,id), tenant-qualified foreign keys and forced row security. Runtime roles are not owners and lack BYPASSRLS.
3. Store no secrets. Use timestamptz with server time, check constraints for states and indexes for due work and tenant queries.
4. Do not change sources.cursor_value semantics for signed files without a compatibility migration. Delivery sources leave it null.
5. Define exact DDL, lock order, role grants and recovery in the reviewed migration. Stop collectors first if a migration rewrites a busy table.

### Transactions and locks

Policy.tx() takes one advisory lock per tenant with a 600 ms lock timeout. Agent authorization, queue claims and lease heartbeats use the same lock, and a failed heartbeat stops its running agent. Public traffic must not be able to hold it up.

| Path | Transaction |
| --- | --- |
| Intake, lifecycle changes, investigation requests and case steps | Policy.tx(). Parse, hash and normalize before opening it. Never hold it across a network call |
| All GET routes | A read transaction that sets the same tenant context, search path and timeouts but takes no tenant lock. It checks membership, capability and scope in the same snapshot as the data, and inserts its audit record. It changes nothing else |
| Delivery and poll leases | Row locks with SKIP LOCKED, then Policy.tx() only to recheck authority and commit the outcome |

A read result is informational. Any later command rechecks authority under Policy.tx(). Allow one in-flight intake transaction per source, limit concurrent locked transactions per tenant at the gateway and return 429 before waiting for a database connection. Use a connection pool separate from the supervisor's. A load test must show that heartbeats and policy stops still succeed while intake and reads run at their quotas.

### Version 1 tables

| Proposed table | Columns beyond PK and timestamps; key relations / constraints |
| --- | --- |
| integrations | type_id, source_id → sources, owner_id → principals, name, state (inactive/enabled/paused/revoked), state_reason, active_revision_id → integration_revisions (nullable), version, fence_epoch; unique tenant/source_id; source binding immutable; enabled requires an active revision |
| integration_revisions | integration_id, revision_no, config_schema_version, digest, sanitized config JSON, credential_ref, retention_ref, freshness_seconds, proposed_by; unique tenant/integration/revision_no; immutable row |
| integration_bindings | revision_id, asset_id → assets, field_profile_ref; unique tenant/revision/asset; immutable; enforce coverage on activation |
| integration_validations | revision_id, digest, status (pending/passed/failed), check_codes, completed_at; one row per run, final once completed; the newest run counts |
| integration_reviews | revision_id, reviewer_id, digest, decision (approve/reject), reason_code, reviewed_at, expires_at; append-only; reviewer must differ from proposer, enforced in the transaction and the database |
| connector_leases | integration_id, revision_id, lease_owner, lease_epoch, credential_epoch, lease_until, next_poll_at, checkpoint_ref, attempts; unique tenant/integration; due index |
| intake_receipts | integration_id, revision_id, source_id, sequence, delivery_key, input_digest, accepted_count, duplicate_count, committed_at; exactly one of sequence and delivery_key; unique tenant/source/sequence and unique tenant/source/delivery_key; immutable |
| intake_receipt_items | receipt_id, ordinal, event_id → events, evidence_id → evidence; unique tenant/receipt/ordinal |
| intake_rejections | source_id, batch identity hash, input_digest, reason_code; no payload; bounded retention |
| public_requests | actor_id, operation, idempotency_key, request_digest, resource_kind, response_ref, expires_at; unique tenant/actor/operation/key |
| case_requests | public_request_id, requester_id, asset_id, intent, rule, state (pending/bound/rejected/expired/cancelled), reason_code, wait_until, case_scope → cases (nullable), revision_id → revisions (nullable); unique tenant/public_request_id |
| case_request_evidence | request_id, evidence_id → evidence; unique tenant/request/evidence |

Backup and restore tests must preserve receipts, fences, checkpoints and case requests. Test first deployment, repeated migration and recovery. The lab profile gets none of these tables.

```mermaid
erDiagram
    TENANTS ||--o{ INTEGRATIONS : owns
    SOURCES ||--o| INTEGRATIONS : binds
    INTEGRATIONS ||--o{ INTEGRATION_REVISIONS : versions
    INTEGRATION_REVISIONS ||--o{ INTEGRATION_BINDINGS : permits
    ASSETS ||--o{ INTEGRATION_BINDINGS : bound
    INTEGRATION_REVISIONS ||--o{ INTEGRATION_VALIDATIONS : checked
    INTEGRATION_REVISIONS ||--o{ INTEGRATION_REVIEWS : reviewed
    INTEGRATIONS ||--o| CONNECTOR_LEASES : schedules
    SOURCES ||--o{ INTAKE_RECEIPTS : commits
    SOURCES ||--o{ INTAKE_REJECTIONS : refuses
    INTAKE_RECEIPTS ||--o{ INTAKE_RECEIPT_ITEMS : includes
    EVENTS ||--o{ INTAKE_RECEIPT_ITEMS : referenced
    PUBLIC_REQUESTS ||--o| CASE_REQUESTS : admits
    CASE_REQUESTS ||--o{ CASE_REQUEST_EVIDENCE : selects
    EVIDENCE ||--o{ CASE_REQUEST_EVIDENCE : referenced
    CASES o|--o{ CASE_REQUESTS : resolved
    REVISIONS o|--o{ CASE_REQUESTS : bound
```

### Direction-only tables

Each arrives with its own feature migration.

| Proposed table | Purpose and constraints |
| --- | --- |
| webhook_nonces | source_id, key_id, nonce hash, expires_at; unique tenant/source/key/nonce; keep longer than the accepted signature age |
| release_receipts | source_id, asset_id, external_key, release_ref, artifact_digest, observed_at, status; unique tenant/source/asset/external_key |
| case_reviews | revision_id → revisions, reviewer_id → principals (human), digest, decision (approve/reject/request_evidence), reason_code; append-only |
| report_exports | requester_id, revision_id (nullable), format, status, content_ref, digest, expires_at |
| report_export_findings | export_id → report_exports, finding_id → findings; unique tenant/export/finding |
| destinations / destination_revisions / destination_reviews | Same pattern as integrations: mutable state and active revision, immutable endpoint alias, credential_ref and data class limit, append-only independent reviews with expiry |
| subscriptions / subscription_revisions / subscription_reviews | Same pattern. A revision pins destination_revision_id, event types, data class and digest |
| subscription_assets | subscription_revision_id, asset_id; unique tenant/revision/asset; immutable |
| delivery_attempts | outbox_id → outbox, subscription_revision_id, logical_event_id, attempt_no, fence_epoch, status, retry_at, receipt_code; unique tenant/outbox/attempt_no; the case revision stays in outbox.rev |

Two existing tables look reusable and are not:

- **approvals** requires an action proposal and allows only approve or deny. It authorizes changes. A case review accepts an advisory result, so it uses case_reviews. It never creates a proposal, approval or authorization, and it does not close the case.
- **exports** is the operations-to-lab transfer record. It requires a case revision and links to verdict_imports. Customer reports use report_exports, so a report can never be released to the lab as a fixture.

A finding counts as reviewed only when case_findings links it to a case whose current revision has an approving case review.

## 6. Integration catalog

All entries below are proposed except the local signed-file adapter and existing offline package/check. Connector releases require synthetic fixture conformance and independent approved staging scope. No vendor SDK permission list is assumed sufficient; review provider documentation and actual permissions at implementation.

| Type / target | Transport and onboarding | Normalization and output | Minimum verification |
| --- | --- | --- | --- |
| Python SDK | Authenticated REST; sync + async, token callback; explicit timeouts | typed DTOs, pagination, idem keys, wait and cancel for own requests | generated golden fixtures, expired token, timeout/retry |
| REST | private HTTPS gateway; OAuth/OIDC or bound workload identity | public schemas above, RFC 9457 problems | auth, schema, RLS, query/cursor and replay tests |
| CLI | same REST SDK; named local profile, secret-store/token callback | JSON and human results with nonzero codes | no secrets in shell history/argv/output, mocked server parity |
| Docker Compose | version-pinned private images, explicit opt-in local demo; external secret refs | health, status, local synthetic source | fresh setup, stop preserves data, no default listener/credentials |
| Inbound webhooks | registered sender, signature/identity, schema and nonce checks | single source and same receipt pipeline | altered bytes, stale timestamp, reused nonce, duplicate, out-of-order and parallel deliveries, one bad delivery not blocking the next, revoke |
| Outbound webhooks / Slack / Jira / ServiceNow | operator-approved scoped destinations; notifications/ticket draft only | finding/case ID, reviewed summary, revision, severity, trace and links | recipient dedup, redaction, egress, retry, stale revision |
| Signed file / identity (existing local) | signed normalized read-only mount; source enrollment | sign-in metadata and heartbeat | existing connector suite plus gateway/cursor parity |
| AWS | approved audit/security finding export or scoped inventory reader | cloud resource metadata, existing findings and source freshness | role scoped to accounts/resources, fixture pagination/throttling |
| Azure | approved identity/activity export and security finding reader | sign-in outcomes, inventory, existing findings | tenant/subscription binding, rotation, redaction |
| Google Cloud | approved log/security finding export and asset inventory reader | cloud metadata, evidence refs, freshness | project and asset binding, pagination and revoke |
| Kubernetes | workload inventory/events read-only list/watch with approved namespace scopes | workload metadata, events, version/cursor | deny secret reads and writes; watch resume, namespace isolation |
| Splunk / Sentinel / Elastic / Wazuh | reviewed read-only alert export/search template, bounded time window | alert summary, occurrence time, severity, opaque evidence | no arbitrary query from model, cursor, redaction, rate limits |
| CrowdStrike / Defender | approved endpoint alert/inventory export | host/workload observation; no remote actions | device scope, throttle, missing data and revoke |
| Grafana / Datadog / OpenTelemetry | approved metrics/log export or existing collector; OTLP reception via bounded edge | flow/service health summaries, sanitized traces and log kinds | filter/redact before storage, no raw bodies, burst/backpressure |
| GitHub / GitLab / Jenkins CI | workload identity/token restricted to enrolled repository/build; import existing SARIF or SBOM findings and release receipts | artifact digest, source reference, finding ID; reviewed SARIF/JSON output | schema, artifact/ref binding, duplicate import, no permission from report |
| External A2A | dedicated authenticated task gateway and pinned public-to-customer card | limited structured investigation request/status and advisory artifact | protocol 1.0, route separation, peer auth, canceled/stale task |
| External MCP | approved server integration, restricted authenticated tools | list scoped findings/coverage, get case status; optional request only later | list/invoke permissions and schema parity, no privileged tools |
| Kubernetes/Helm | pinned OCI images and chart, private ingress, managed DB, per-service identities | health, quotas, coverage and scaled workers | chart lint/render, isolated test cluster, recovery and upgrade |

For CI/CD, prefer reusable pipeline steps consuming existing tools' reports, not custom exploitation or broad scanning. Normalize a reviewed subset of SARIF 2.1.0; enforce bounded files and known artifact/build scope, no fetching paths from report, never execute embedded instructions. Export reviewed code findings to compatible GitHub code scanning or case system; generic findings use JSON. CI can recommend review, not authorize deployment changes; any fail gate is explicit organization policy with documented false-positive handling.

For OTLP, use existing [Collector](https://opentelemetry.io/docs/collector/) rather than a full new agent on each node; edge config allowlists receivers and transformations, authentication and source mapping. A lightweight outbound relay is optional for isolated sites (bounded disk queue, encryption, resume and credential rotation). No inbound port is required on customer hosts by default. Avoid host-root privileges, raw packet capture and sensitive headers. A connector status is stale when not reporting, independent of severity.

## 7. SDK, CLI and external AI contracts

Conceptual use, not available in current release:

```python
from mutex_ai_client import MutexClient

# Example in a future approved synthetic environment.
client = MutexClient(base_url="https://mutex.example.invalid", token_provider=token_provider)
case = client.investigations.create(
    asset_id=approved_asset,
    evidence_refs=reviewed_refs,
    intent="review_identity",
    idempotency_key=request_id,
)
status = client.investigations.get(case.investigation_id)
```

1. The client uses HTTPX with verified TLS, no redirects to unapproved destinations, local limits and bounded jittered retries for safe reads and idempotent writes only. It has sync and async variants and typed exceptions, and it does not issue grants.
2. The token provider resolves credentials from an approved store. Never accept a long-lived token as a CLI argument.
3. Respect Retry-After and poll with a bounded deadline. Cancelling withdraws the request and does not stop a running investigation.
4. Consider optional SSE after an authorization, retention and replay review. Cursor polling is the baseline.

The CLI ships in the client distribution as mutex-ai-client. The existing mutex-ai command stays with the runtime, so the two never compete for one name.

| Delivered with | Subcommands |
| --- | --- |
| IP04 | integration types/list/show/validate; assets list/show; events submit (local sanitized fixture); coverage list; doctor |
| IP05 | investigations request/status/cancel |
| Later packages | findings list/show; export status/download |

Use an explicit profile and scope, offline evaluation by default and optional JSON output. Never install, enable or activate anything implicitly. Exit 0 success, 2 invalid input, 3 auth or scope, 4 conflicting state, 5 transient or unavailable.

### External A2A and MCP

Direction only.

1. External A2A exposes one facade service card, not an additional ADK role. It advertises bounded structured skills: request an authorized case, check own case status and cancel own request.
2. Authenticate the service identity and tenant, persist the request and return a durable public task ID with pollable state.
3. The facade calls the same public application service as REST. The case service admits C0 and delegates internally over the existing authenticated A2A routes. There are no direct Blue, Purple or Red calls, internal tokens or internal artifacts.
4. Map the [public status](#public-status) to A2A task states. Return review_required and completed as sanitized advisory artifacts, and failures and gaps as explicit terminal states.
5. An A2A cancel follows the same [cancellation rule](#cancellation). It ends the public task and never cancels the shared case or another principal's work.
6. The external MCP server starts read-only with coverage_list, findings_list and case_status. Discovery and invocation reauthorize through the public services. The optional investigation_request needs separately approved scope and uses the same idempotent path.

The facade contracts share the public DTOs and scope checks:

| Facade entry | Input | Output |
| --- | --- | --- |
| A2A request | exactly one structured InvestigationRequest data part | own durable task ID and accepted status; terminal advisory InvestigationView |
| A2A get/cancel | own task ID, reason code for cancel | current scoped task state; cancel withdraws only the caller's request |
| MCP coverage_list | optional authorized asset_id, cursor, limit | Page[CoverageView] |
| MCP findings_list | optional authorized asset_id, severity, cursor, limit | Page[FindingView] |
| MCP case_status | authorized investigation_id | InvestigationView |
| MCP investigation_request (deferred) | InvestigationRequest + idempotency key | InvestigationView (accepted intent only) |

Neither facade exposes arbitrary URLs, SQL, shell, raw tool calls, session memory, approval or execution operations. Agents cannot self-enroll, approve, or grant.

## 8. Deployment and config contract

Keep current MUTEX_AI_PROFILE offline/development; do not make a new production setting valid merely by documenting it. Proposed independent IntegrationSettings (validated at startup): gateway bind (private), public API audience/issuer refs, config_revision, max_body_bytes 262144, max_items 100, max_page 100, per-tenant request/worker and byte limits, default request/poll deadline 30s, lease and heartbeat settings, idempotency retention, delivery attempt limits, approved secret/endpoint profiles, telemetry egress/region, deployment gate record. All numeric values provisional and bounded by policy; deadline must fit lease/grant; disable connector type if unqualified or policy/audit unavailable. Use separate trust domain for lab. No secrets in YAML or environment templates; provide secret references only. Example of a future reviewed synthetic config:

```yaml
schema: mutex_ai.integration-config.v1
profile: synthetic
enabled: false
connector:
  type: signed_identity_file
  version: "1"
  source_ref: demo-source
  allowed_asset_refs: [demo-login]
  credential_ref: demo-source-key-ref
  retention_policy_ref: synthetic-demo-retention
  freshness_seconds: 60
```

Provision order: reviewed image/lock digests, zone network and credentials, PostgreSQL migration with operator role, runtime roles/issuer, API gateway and workers, synthetic fixture, acceptance checks and only then approved connector. Compose must bind local-only and keep lab distinct, no default high-privilege accounts or host mounts. Helm: separate workloads/service accounts for ingress, collector, case host, A2A roles, dispatcher; start with replicas according to quota; NetworkPolicy deny by default, explicit egress, secret manager/workload identity, probes for dependency readiness (no secret output), independent migration job, persistent DB backups, pod disruption budgets, resource requests/limits and replica/failover tests. Rollout canary, forward-only schema compatibility, rollback previous verified images only if schema compatible; otherwise recovery plan. Managed cloud is deferred pending dedicated review of regional storage, private connectivity, SSO tenant provisioning, customer-managed secrets and incident obligations. Do not expose local Compose or the future gateway until gates close.

## 9. Authorization, observability and failure matrix

| Control point | Identity/guard | Behavior on failure |
| --- | --- | --- |
| Gateway | verified issuer/audience/expiry, membership, scoped capability, rate and size | fixed problem, audit deny, no DB effect |
| Source & registry | independent source identity and active approved revision, credential epoch | refuse poll/ingest, stale/unavailable coverage |
| Transaction | tenant RLS, source/asset binding, digest/sequence, lease fence and audit | rollback, no ACK/cursor advancement |
| Case ingress | deterministic request policy and evidence membership | no agent grant; explicit gap/status |
| ADK/A2A/MCP | existing authenticated sender graph, App guardrails, revision/lease/budget and typed MCP gates | deny, recover or cancel per runtime design |
| Notification | destination approval/filter/epoch, redaction, verified network egress | no delivery or bounded retry, alert |
| Review | human identity, latest exact revision/digest, separation of duties | reject stale or agent-supplied approvals |
| Lab | reviewed synthetic transfer broker; separate issuer/DB/network | quarantine invalid package, never dispatch operations effect |

Threat cases include malicious event text, forged approvals/metadata, cross-tenant ID and cursor guessing, duplicate/late batch, SSRF through connector config/destinations, stale/revoked worker commit, raw secrets in logs or model context, over-broad provider roles, backlog exhaustion and unauthorized external agent access. Treat retrieved content as untrusted; normalize allowlisted fields and prevent it from steering model permissions/network/tool arguments. Enforce no provider fallback outside approved data boundary. No external inference until allowed. Audit service-owned decisions with trace_id, actor, integration/source/revision, scoped subject refs, decision/error code, configuration digest and timestamp. Metrics include accepted/denied/duplicate counts, event lag, due/last heartbeat, stale source counts, queue depth, lease recovery, delivery attempts and age, case time-to-review, reviewer agreement; avoid secrets or uncontrolled IDs in labels. Trace external receipt → case revision → A2A task → reviewed artifact → export using opaque references; retain according to approved policies. SLO targets measured under agreed load, not invented. Audit or scope uncertainty stops new effects; source interruption must show gap, never a clean bill of health.

## 10. Test and delivery matrix

| Work package | Positive tests | Negative and recovery tests |
| --- | --- | --- |
| Public API/SDK/CLI | typed response, paging, golden OpenAPI, same API from SDK/CLI | expired token, wrong audience, tenant mix, stale ETag, idem digest conflict, rate limit |
| Registry | draft/validate/review/enable/stop, secret rotation | same actor approval, expired approval pauses intake, draft pending while the active revision runs, unknown descriptor, invalid config/schema, revoke during work |
| Intake | signed fixture, valid batch, heartbeat, single receipt | malformed/oversized input, bad signature, duplicate/gap/conflict in each ordering mode, parallel deliveries, concurrent intake and correlation with no skipped event, secret canary, commit/ack crash |
| Load isolation | intake and reads at quota | lease heartbeats, policy stops and cancellation still succeed; lock timeout returns a retryable 503 |
| Poll/checkpoint | bounded paging, stable resume | outage, throttle, old lease, restart, credential rotation |
| Case + agents | C0/B0/B1 first using ADK/A2A, durable sessions, advisory gaps; request opens, joins or reopens a case; every public status | cross-zone/cross-tenant, invalid, withdrawn or stale evidence, closed case not reopened by old evidence, wait expiry, cancel leaves shared work running, no unapproved mutation |
| Notifications | dedup logical delivery, reviewed report | endpoint rejected, revoked subscriber, no leaked fields, failed ack, DLQ |
| Provider conformance | each fixture and normalization version | missing field, unsupported schema, cursor invalid, revoked scope, saturation |
| CI/CD and collectors | SARIF/JSON import/export and OTLP fixtures | artifact mismatch, redaction, duplicate delivery, overload/backpressure |
| A2A/MCP facade | scoped case request/read, interoperable test clients | caller tries internal roles, arbitrary tool, unapproved skill, stale/cancelled task |
| Compose/Helm | local rehearsal, upgrade, manifest validate, restore | network isolation, wrong profile, absent secrets, failover, migration mismatch |

Use unit tests with fake clock/token/source and synthetic data; contract snapshots; disposable PostgreSQL with real transactions/concurrency/RLS; in-process API test client; offline ADK/A2A SDK probes; provider emulator/recorded sanitized fixtures; isolated integration and failure/recovery exercises; independent security and privacy review. No production network during routine CI. Start with make docs/check/smoke/pre-commit. Runtime work must include make integration on a disposable cluster and package verification. Benchmarks establish throughput, lag and fairness baselines; measure false positives using labeled synthetic evidence. Every component must pass scope and negative tests before enablement, then G1–G7 and separately approved single-source read-only staging qualification. Refer to [implementation plan](https://github.com/himanshu231204/mutex-ai/blob/0f372b4e65b7bf2b5ada4aaf5f5bf760e7bcfa0e/.superpowers/plans/2027-01-02-integration-platform.md) for order and [roadmap](roadmap.md) for existing issue dependencies. All interfaces in this document require implementation and compatibility review; no issue closes from a design-only PR.
