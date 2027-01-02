# mutex-ai Integration Platform — low-level design

**Proposed, unimplemented contracts.** The [HLD](integration-platform-hld.md) defines the scope and deployment architecture. Existing [agent API/MCP contracts](api.md), [A2A profile](a2a.md), [case service](case-service.md), [connector manager](connector-manager.md), [policy](policy.md), [supervisor](supervisor.md) and [database](database.md) remain authoritative for internal behavior. Do not implement a second agent runtime, use public REST for peer delegation, or broaden any permission to satisfy an example. No example here authorizes connection to a live target.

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
    client/             # typed sync/async HTTP client (future separate distribution)
    cli/                # uses client; no direct database access
```

Begin with a single versioned contract and generate a separate public OpenAPI document from strict Pydantic v2 DTOs; the existing operations/lab OpenAPI and MCP exports must not change. Prefer verified installed SDKs for supported protocol bindings. Keep Python packaging backward compatible: current import is mutex_ai, current CLI only has check/init/migrate/status/seed. Add versioned commands later, avoid forcing customers to install the runtime when a thin independently versioned client can suffice. Review names and package metadata before publishing any SDK. Do not add new packages, entry points, migrations or dependencies in this design PR.

Every request carries a server-created PrincipalContext(tenant_id, principal_id, audience, allowed_capabilities, expiry, trace_id); membership/revocation is checked in the owning tenant transaction. Application services accept structured request DTOs plus this context, not bearer tokens or unconstrained dictionaries. Storage transactions use composite tenant keys and the existing policy helpers. Models never implement ingestion or authorization.

## 2. Public REST contract

Base prefix /v1, HTTPS only, authenticated even in private networks; negotiate JSON. OpenAPI operation IDs stable. Requests use snake_case; responses use UTC RFC 3339 timestamp strings and opaque IDs. Strict Pydantic validation: unknown fields rejected, finite enums, bounded arrays/strings, timezone-aware times, no raw bytes or arbitrary destination URLs. Tenant never appears as a client-selected authority. Path IDs are resolved within the authenticated tenant; wrong-tenant references return a non-disclosing 404. All list endpoints use opaque signed cursor tied to query, tenant and principal, default limit 50, max 100, stable (created_at,id) order; no unbounded exports. Explicit API/model version compatibility and deprecation windows must precede GA. Internal private endpoint /internal/v1/agents/ID/invoke is not part of this API.

| Method/path | Request | Response / status | Required proposed capability |
| --- | --- | --- | --- |
| GET /v1/capabilities | — | ApiCapabilities, 200 | api.read |
| POST /v1/assets | AssetCreate | AssetView, 201 | asset.enroll |
| GET /v1/assets | cursor, status | Page[AssetView], 200 | asset.read |
| GET /v1/assets/{id} | — | AssetView, 200 | asset.read |
| GET /v1/connector-types | — | Page[ConnectorType], 200 | integration.read |
| POST /v1/integrations | IntegrationCreate | IntegrationView, 201 (draft) | integration.manage |
| GET /v1/integrations | cursor, status | Page[IntegrationView], 200 | integration.read |
| GET /v1/integrations/{id} | — | IntegrationView, 200 | integration.read |
| PUT /v1/integrations/{id}/configuration | ConfigRevisionCreate, If-Match | IntegrationView, 200 (new draft) | integration.manage |
| POST /v1/integrations/{id}/validate | RevisionRef | ValidationReceipt, 202 | integration.manage |
| GET /v1/validations/{id} | — | ValidationReceipt, 200 | integration.read |
| POST /v1/integrations/{id}/approve | ReviewDecision | ReviewReceipt, 201 | integration.review (human) |
| POST /v1/integrations/{id}/enable | RevisionRef, If-Match | IntegrationView, 200 | integration.manage |
| POST /v1/integrations/{id}/pause | RevisionRef, If-Match | IntegrationView, 200 | integration.manage |
| POST /v1/integrations/{id}/revoke | ReasonCode, If-Match | IntegrationView, 200 | integration.revoke |
| POST /v1/events | EventBatch | IntakeReceipt, 201 committed; 200 identical retry | event.ingest:source_id |
| POST /v1/findings/import | FindingBatch | IntakeReceipt, 201 committed; 200 identical retry | finding.ingest:source_id |
| POST /v1/receipts/import | ReleaseReceiptBatch | IntakeReceipt, 201 committed; 200 identical retry | release.ingest:source_id |
| GET /v1/intake-receipts/{id} | — | IntakeReceipt, 200 | integration.read or own source |
| GET /v1/coverage | asset_id, cursor | Page[CoverageView], 200 | coverage.read |
| POST /v1/investigations | InvestigationRequest | InvestigationView, 202 | case.request |
| GET /v1/investigations | cursor, state | Page[InvestigationView], 200 | case.read |
| GET /v1/investigations/{id} | — | InvestigationView, 200 | case.read |
| POST /v1/investigations/{id}/cancel | ReasonCode | InvestigationView, 202 | case.cancel |
| GET /v1/findings | cursor, severity, asset_id | Page[FindingView], 200 | finding.read |
| GET /v1/findings/{id} | — | FindingView, 200 | finding.read |
| POST /v1/approvals | ReviewDecision | ReviewReceipt, 201 | case.review (human) |
| POST /v1/subscriptions | SubscriptionCreate | SubscriptionView, 201 (draft) | delivery.manage |
| GET /v1/subscriptions | cursor, status | Page[SubscriptionView], 200 | delivery.read |
| GET /v1/subscriptions/{id} | — | SubscriptionView, 200 | delivery.read |
| POST /v1/subscriptions/{id}/approve | ReviewDecision | ReviewReceipt, 201 | delivery.review (human) |
| POST /v1/subscriptions/{id}/enable | RevisionRef, If-Match | SubscriptionView, 200 | delivery.manage |
| POST /v1/subscriptions/{id}/pause | ReasonCode, If-Match | SubscriptionView, 200 | delivery.manage |
| POST /v1/subscriptions/{id}/revoke | ReasonCode | SubscriptionView, 200 | delivery.manage |
| POST /v1/exports | ExportRequest, Idempotency-Key | ExportView, 202 | export.request |
| GET /v1/exports/{id} | — | ExportView, 200 | export.read |
| GET /v1/exports/{id}/content | — | Scoped bounded report, 200 | export.read |
| GET /v1/audit | bounded time window, cursor | Page[AuditView], 200 | audit.read |

Capabilities above are **proposed external permissions**, not runtime grants or implemented roles. Map them explicitly in a reviewed policy migration; never mint agent/tool JWTs from a public token. Every capability also intersects tenant, source/asset allowlist and data classification. For approvals, only a verified human reviewer who is not the configuration proposer may approve the exact revision; no approval endpoint can execute an action. In the initial read-only scope omit or disable unimplemented approval/action routes in capabilities. Subscriptions use previously approved destination records and independently reviewed configuration, not arbitrary URLs. Changes require replacement with a new reviewed subscription or revision; approve/enable checks include the destination version and digest. A draft never delivers. Inbound webhooks at POST /v1/webhooks/{source_id} are adapters to the same intake transaction; token or signed-source identity resolves to exactly that enrolled source. No bypass of event ingestion permissions.

### DTO dictionary

| DTO | Required fields and validation |
| --- | --- |
| AssetCreate | external_key (1–128), owner_id (existing tenant principal), criticality (low/medium/high/critical); authorized administrator only |
| AssetView | id, external_key, owner_id, criticality, version, created_at; filter by caller scope |
| ConnectorType | type_id, version, config_schema_digest, supported_event_versions, direction, capabilities, data_classes, qualification (synthetic_only/staging_qualified/qualified scope) |
| IntegrationCreate | connector_type, connector_version, name, source_key, asset_refs (1–100 approved), config (descriptor-specific object), credential_ref (opaque), retention_policy_ref, freshness_seconds (approved bounded value); reject credentials and arbitrary URLs in config |
| ConfigRevisionCreate | expected_version, typed config, source binding, approved destination/secret references; changing scope invalidates prior approval |
| RevisionRef / ReasonCode | revision_id + digest for enable/validate; fixed reason enum for pause/revoke/cancel; optional reviewed bounded note excluded from model |
| IntegrationView | id, revision_id, config_digest, version, lifecycle_state, health_state, source_id, coverage_summary, validation_status, created_at, updated_at; no secret values |
| ValidationReceipt | validation_id, revision_id, digest, status (pending/passed/failed), fixed check codes, completed_at (nullable); no provider raw errors |
| ReviewReceipt | review_id, subject_ref, revision, digest, decision, reviewer_ref, reviewed_at, expires_at; approval scope is the reviewed configuration or case revision only |
| EventBatch | schema_version, source_id, sequence, heartbeat (UTC), events (0–100, max 256 KiB entire body); each event has source_event_id, asset_id, observed_at, kind, typed data |
| FindingBatch | same envelope; items include provider_finding_id, asset_id, build_ref, severity enum, observed_at, state, optional approved advisory refs; no raw code or credentials |
| ReleaseReceiptBatch | same envelope; receipt_id, asset_id, release_ref, artifact_digest, observed_at, status and sanitized health summary; receipt is evidence, not authorization |
| IntakeReceipt | receipt_id, source_id, sequence, input_digest, status, accepted_count, duplicate_count, normalized evidence_refs, committed_at; no raw event/given key |
| CoverageView | source_ref, asset_ref, expected_interval_s, last_heartbeat, last_observed_at, freshness (unknown/fresh/stale/unavailable), error_code; below threshold not "secure" |
| InvestigationRequest | asset_id, evidence_refs (1–100 linked, unexpired), intent enum (review_identity/review_findings/review_release), deadline_s (bounded by policy), idempotency key header; no command, role, free-form target or grants |
| InvestigationView | investigation_id, case_ref, revision (if bound), status (queued/admitted/running/review_required/completed/failed/cancel_requested/cancelled), task_ref (opaque public reference if admitted), progress_code, result_ref, gap_codes, trace_id, timestamps; redact internal session IDs |
| FindingView | id, asset_ref, source_ref, category, severity, confidence enum, evidence_refs, gap_codes, observed_at, state, reviewed, proposed_fix_ref (optional); no secret or unrestricted artifact reference |
| ReviewDecision | subject_ref, subject_type (integration_revision/subscription_revision/case_revision), expected_revision, digest, decision enum (approve/reject/request_evidence), reason_code; verified human identity outside body |
| SubscriptionCreate | destination_ref (enrolled), event_types allowlist, asset_refs, max_data_class; no callback address supplied by untrusted event |
| SubscriptionView | id, version, revision_id, config_digest, destination_ref, lifecycle_state, delivery_health, reviewed_at, created_at; no URL credential or signer key |
| ExportRequest | format (json/sarif), reviewed finding_refs (1–100), optional case revision reference; scope and format constraints checked; no arbitrary query or paths |
| ExportView | export_id, format (json/sarif), status, digest, expires_at, scoped authenticated retrieval reference; no public presigned unrestricted URL |
| ApiCapabilities | api_version, supported connector/event schema versions, enabled endpoints/intents, maximum limits, qualification flags |
| AuditView | receipt_id, event_code, actor_ref, asset_or_case_ref, decision, occurred_at, trace_id; redacted according to role |

Illustrative synthetic request (not runnable with 0.1.0a1):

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

Use RFC 9457 [problem details](https://www.rfc-editor.org/rfc/rfc9457.html) with type (stable URI in project namespace), title, status, safe detail, request_id, error_code and retryable boolean. Never expose Pydantic input values, SQL, tokens, stack traces or other tenants. 400 malformed JSON; 401 missing/invalid identity; 403 authenticated but forbidden capability; 404 unknown or out-of-scope refs; 409 conflicting sequence/digest, lifecycle or idempotency reuse; 412 stale If-Match; 413 oversized; 415 unsupported encoding/media; 422 well-formed invalid schema; 429 rate quota; 503 unavailable policy/audit/DB; 5xx fixed retryable code if safe. Include Retry-After for bounded throttling/service recovery. 202 only acknowledges durable async intent, not completed work. Use opaque Location for new resource. Mutating commands require Idempotency-Key scoped to tenant, principal, operation and canonical request digest; same key/same body returns original committed receipt, different digest 409. Retain keys at least approved retry horizon (proposed default 24h; for ordered intake retain cursor/digest evidence across key expiry). Reauthorize every lookup/replay, never return a previously authorized receipt after access revocation. Conditional update uses ETag derived from monotonic version; store response reference, not sensitive JSON.

## 3. Connector extension contract

Define a reviewed ConnectorDescriptor with pinned type/version, direction, Pydantic config/envelope schemas, schema digest, supported asset/event types, permission-profile identifier, credential-reference kind, permitted egress aliases, declared cost limits, heartbeat and qualification status. Static allowlisted registry maintained by project operators; no package installation or code execution selected by an event/model. Per-provider adapters contain no agent or model call. Example conceptual protocols (type declarations, not an implementation):

```python
class ConnectorAdapter(Protocol):
    descriptor: ConnectorDescriptor

    async def validate_config(self, config: ApprovedConfig) -> ValidationReceipt: ...
    async def health(self, context: ConnectorContext) -> HealthObservation: ...
    async def poll(self, context: ConnectorContext, cursor: Cursor | None) -> SourcePage: ...
    def normalize(self, page: SourcePage) -> NormalizedBatch: ...
```

Push adapters use verify/parse/normalize without poll. All adapters receive a constrained read capability from a credential broker, known endpoint aliases and bounded cursor, time, request and byte budgets, tenant/source binding, version and lease context. No raw database/session handle, unrestricted network client or general-purpose shell. Credential broker resolves scoped identity only inside worker; rotation changes credential epoch, not source identity. Connectors return typed observations and stable provider IDs with timestamps; canonical ingress schema is smaller than provider schema. Store raw evidence only under a separately approved retention policy outside model context, with opaque evidence refs. Initial release stores normalized metadata only. Failed normalization returns fixed reasons and source health, never an untrusted payload in logs. Adapters are evaluated using synthetic recorded fixture data, not production endpoints.

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> validating
    validating --> draft: failed
    validating --> validated: passed
    validated --> approved: independent review
    approved --> enabled: gate + exact revision
    enabled --> paused: operator or health policy
    paused --> enabled: revalidate and approve as needed
    draft --> revoked
    validated --> revoked
    approved --> revoked
    enabled --> revoked
    paused --> revoked
    revoked --> [*]
```

Each integration binds exactly one enrolled source; a source may cover multiple approved assets only when its adapter and coverage policy support that. Legacy signed-file v1 is one source per asset. Group integrations in the UI, not as alternate identities. New config creates an immutable draft revision. Active prior config remains pinned until explicit atomic activation of approved new revision; revoke/pause fences prior leases immediately; revoked integration cannot re-enable. Health is separate from lifecycle (unknown, healthy, degraded, stale, unavailable); a successful validation or heartbeat is not proof that no vulnerabilities exist. Re-enrollment creates a new source identity and independently reviewed binding. Each activation requires a qualification gate for the exact connector, schema, environment and scope; default synthetic only.

## 4. Ingestion, scheduling and notifications

### Atomic ingestion

1. Verify source token/signature and replay envelope, enforce allowed content type and decompression/size limits before parsing. For signed webhooks verify original bytes, timestamp and nonce before JSON parsing; select key by enrolled source + key ID, allow reviewed overlap during rotation. Keep legacy signed file framing and limits per [existing contract](connector-manager.md); signed-file sequence digest is over original bytes, not reserialized JSON.
2. Bind declared source and assets to server-side enrollment and scope; reject disabled/revoked/expired credentials. Validate UTC times, schema, event kinds and bounded fields. Normalize allowed fields deterministically; strip secrets, free text and unnecessary identifiers. Hash source IDs as existing connector requires. OCSF and CloudEvents mappings are versioned transforms at the edge, not trusted internal claims.
3. Within one short operations tenant transaction, lock enrolled source/checkpoint, recheck policy, active revision, lease/credential epoch and sequence. Same committed sequence+digest returns stored receipt; conflicts reject; sequence gap rejects without advancing cursor. Check repeated external event IDs match prior normalized facts, else abort batch. Insert or reconcile events/findings/release evidence, coverage, intake receipt, cursor and audit together. Append a durable correlation/outbox intent referencing receipt (not raw data). On conflict entire transaction rolls back; record fixed failure status/audit in a separate scoped transaction if available.
4. Acknowledge only after commit; crash recovery looks up the stable receipt. A replay of an old acknowledged batch must not refresh heartbeat. Heartbeats may carry no events and update coverage only with a valid increasing sequence/time. Retention cleanup never removes evidence needed by an active case/legal hold, and cannot make a replay look new.
5. Case service periodically scans committed eligible events/receipts and applies trusted rules; it alone creates work/revision/task/session/grant/queue atomically. Investigations requested through REST or external agents are durable intents to this service, not direct row writes. C0 admission remains the only operations root per [case service](case-service.md). Cases currently cover one asset; generalized multi-asset cases/finding correlation need separate design and tests. No inference for ingestion, authorization, or retries.

### Pull scheduling

Worker claims a due enrolled source with bounded row lock/lease; versioned fence epoch plus owner identifies attempt. Use database time for expiry. Refresh only current lease without holding a transaction during remote read. Poll with deadline, concurrency per tenant/source and exponential backoff with jitter; honor provider throttling. Cursor/page limits and normalized event IDs provide durable resume; advance cursor only on committed receipt and reject stale lease at commit. On cancel/revoke, mark source unavailable, prevent future claims, invalidate epoch and close connections; delayed result cannot commit. Unknown gaps/overflows must surface coverage degradation and operator notice; never silently mark fresh.

### Outbound delivery

A reviewed case/finding changes a service-owned record and writes a notification intent in the same transaction, referencing immutable revision and minimal projection. Fan out to authorized destination subscriptions with unique tenant/subscription/event/revision identity. Dispatcher leases, rechecks destination approval, audience, tenant, revision, retention and delivery epoch; generates JSON CloudEvents envelope and signed timestamp/attempt nonce/key ID. Stable event ID permits recipient deduplication. Egress uses operator-approved HTTPS destinations, resolved and verified via restricted proxy; block redirects, unapproved IP/ports and private metadata paths; do not allow payload-controlled callbacks. No webhook includes approval grants, agent state or raw evidence. 2xx acknowledges delivery, network ambiguity retries with same event ID, 429/5xx backoff with retry-after, permanent errors dead-letter to owner with redacted metadata. Default proposed max 8 attempts over 24h and bounded queue. Never retry prohibited or revoked destination; replay requires independent review and retains logical ID. Delivery confirmation is not proof of external exactly-once effect. Any future action goes through [independent executor](distributed-execution.md), not delivery dispatcher.

## 5. PostgreSQL design and state ownership

Use current operations tables assets, sources, coverage, events, evidence, findings, cases, work/revisions, tasks, audit and outbox; their existing columns/keys/roles are the source of truth. Do not duplicate case or ADK sessions. No cross-zone DB links. Proposed append-only operations migration(s), number assigned after schema review, with composite PK (tenant_id,id), tenant-qualified FKs and forced RLS on every tenant table. No secrets in these rows. Use timestamptz with server time and check constraints for enumerated states; indexes support due-work and tenant queries. Roles and RLS tests must cover pooled context reset. Design entities:

| Proposed table | Columns beyond PK and timestamps; key relations / constraints |
| --- | --- |
| integrations | type_id, source_id → sources, owner_id → principals, name, state, active_revision_id, version, fence_epoch; unique tenant/source_id; source binding immutable |
| integration_revisions | integration_id, revision_no, config_schema_version, digest, sanitized config JSON, credential_ref, retention_ref, proposed_by, validation_status, created_at; unique tenant/integration/revision_no, immutable body |
| integration_bindings | revision_id, asset_id → assets, field_profile_ref; unique tenant/revision/asset; enforce coverage on activation |
| integration_reviews | revision_id, reviewer_id, digest, decision, reviewed_at, expiry; append-only, reviewer != proposer enforced in service & transaction |
| connector_leases | integration_id, revision_id, lease_owner, lease_epoch, credential_epoch, lease_until, next_poll_at, checkpoint_ref, attempts; unique tenant/integration; due index |
| intake_receipts | integration_id, revision_id, source_id, sequence, input_digest, accepted_count, duplicate_count, committed_at, receipt_status; unique tenant/source/sequence |
| intake_receipt_items | receipt_id, ordinal, event_id or finding_id or release_receipt_id, evidence_id optional; exactly one type; composite FK, unique tenant/receipt/ordinal |
| release_receipts | source_id, asset_id, external_key, release_ref, artifact_digest, observed_at, status, evidence_ref; unique tenant/source/asset/external_key |
| public_requests | actor_id, operation, idempotency_key, request_digest, resource_kind, response_ref, expires_at; unique tenant/actor/operation/key |
| case_requests | requester_id, asset_id, evidence set reference (via child table), intent, accepted_revision ref, status, case_scope ref nullable, request_id; unique tenant/request_id |
| case_request_evidence | request_id, evidence_id → evidence; unique tenant/request/evidence |
| destinations | type, approved endpoint alias, owner_id, credential_ref, data_class_limit, current_version, state; no arbitrary URL |
| subscriptions | destination_id, configuration_digest, event_types, state, active_version, fence_epoch; subject relation via subscription_assets |
| subscription_assets | subscription_id, asset_id, unique tenant/subscription/asset |
| delivery_attempts | outbox_id → existing outbox, subscription_id, revision_id → revisions, logical_event_id, attempt_no, fence_epoch, status, retry_at, receipt_code; unique tenant/subscription/logical_event_id/attempt_no; due index |

Reuse exports for report references/digests and existing approvals/authorizations for case review; no write approval tables conflated with integration activation. For webhook fanout use outbox topic plus dedup_key incorporating subscription/event/revision and durable delivery state; exact DDL/lock order, FK cycles, row-level policy role grants and migration plan are subsequent reviewed migration work. Do not change current sources.cursor_value semantics for signed files without compatibility migration. Retention policies are reviewed server configuration refs (not model state). Use transaction-local tenant context and row-level policy; roles are non-owner without BYPASSRLS. DB backup/restore test preserves receipts, fences, checkpoints and outbox; test initial deployment, repeated migrate and recovery with both operations/lab profiles.

```mermaid
erDiagram
    TENANTS ||--o{ INTEGRATIONS : owns
    SOURCES ||--o| INTEGRATIONS : binds
    INTEGRATIONS ||--o{ INTEGRATION_REVISIONS : versions
    INTEGRATION_REVISIONS ||--o{ INTEGRATION_BINDINGS : permits
    ASSETS ||--o{ INTEGRATION_BINDINGS : bound
    INTEGRATION_REVISIONS ||--o{ INTEGRATION_REVIEWS : reviewed
    INTEGRATIONS ||--o| CONNECTOR_LEASES : schedules
    SOURCES ||--o{ INTAKE_RECEIPTS : commits
    INTAKE_RECEIPTS ||--o{ INTAKE_RECEIPT_ITEMS : includes
    EVENTS ||--o{ INTAKE_RECEIPT_ITEMS : referenced
    FINDINGS ||--o{ INTAKE_RECEIPT_ITEMS : referenced
    RELEASE_RECEIPTS ||--o{ INTAKE_RECEIPT_ITEMS : referenced
    PUBLIC_REQUESTS ||--o| CASE_REQUESTS : admits
    CASE_REQUESTS ||--o{ CASE_REQUEST_EVIDENCE : selects
    EVIDENCE ||--o{ CASE_REQUEST_EVIDENCE : referenced
    CASES o|--o{ CASE_REQUESTS : resolved
    DESTINATIONS ||--o{ SUBSCRIPTIONS : approved
    SUBSCRIPTIONS ||--o{ SUBSCRIPTION_ASSETS : filters
    OUTBOX ||--o{ DELIVERY_ATTEMPTS : retries
    SUBSCRIPTIONS ||--o{ DELIVERY_ATTEMPTS : delivers
```

## 6. Integration catalog

All entries below are proposed except the local signed-file adapter and existing offline package/check. Connector releases require synthetic fixture conformance and independent approved staging scope. No vendor SDK permission list is assumed sufficient; review provider documentation and actual permissions at implementation.

| Type / target | Transport and onboarding | Normalization and output | Minimum verification |
| --- | --- | --- | --- |
| Python SDK | Authenticated REST; sync + async, token callback; explicit timeouts | typed DTOs, pagination, idem keys, wait/cancel only approved case | generated golden fixtures, expired token, timeout/retry |
| REST | private HTTPS gateway; OAuth/OIDC or bound workload identity | public schemas above, RFC 9457 problems | auth, schema, RLS, query/cursor and replay tests |
| CLI | same REST SDK; named local profile, secret-store/token callback | JSON and human results with nonzero codes | no secrets in shell history/argv/output, mocked server parity |
| Docker Compose | version-pinned private images, explicit opt-in local demo; external secret refs | health, status, local synthetic source | fresh setup, stop preserves data, no default listener/credentials |
| Inbound webhooks | registered sender, signature/identity, schema and nonce checks | single source and same receipt pipeline | altered bytes, stale timestamp, duplicate/out-of-order, revoke |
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
from mutex_ai.client import MutexClient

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

Client uses HTTPX with verified TLS, no redirects to unapproved destinations, local limits and bounded jitter retries for safe reads and idempotent writes only. Supports async variant and typed exceptions; client does not issue grants. Token provider resolves credentials from approved store; never accept long-lived token as a CLI argument. Respects Retry-After, polls with bounded deadline; cancellation is request, not proof of cancellation until status confirms. Optional SSE after authorization/retention/replay review; baseline cursor polling.

Proposed CLI subcommands: mutex-ai integration types/list/show/validate; assets list/show; events submit (local sanitized fixture), investigations request/status/cancel, findings list/show, coverage list, export status/download, doctor. Explicit profile and scope; default offline evaluation, optional JSON output; no implicit install/enable or production activation. Exit 0 success, 2 invalid input, 3 auth/scope, 4 conflicting state, 5 transient/unavailable; document scripting compatibility. The current CLI remains as-is until reviewed implementation.

External A2A exposes one new facade service card, not an additional ADK role. Advertise supported protocol and bounded structured skills (request authorized case, check own case status, cancel own pending request). Authenticate service identity and tenant; validate and persist the request, return durable public task ID and pollable task state. A2A facade forwards only a case_request intent to the same public application service; case service admits C0 and delegates internally over existing authenticated A2A routes. No direct B/P/R calls or internal tokens/artifacts. Map completed review to sanitized advisory artifact, failures/gaps to explicit terminal statuses; cancel the requester intent and its owned task only when the case service confirms current authority. If multiple requests correlate to one case, cancelling a requester never automatically cancels the shared case or another principal's tasks. Report the actual confirmed state after reconciliation. The external MCP server starts read-only with tools `coverage_list`, `findings_list`, `case_status` strict bounded Pydantic schemas; discover/invoke reauthorize through public services. Optional `investigation_request` requires separately approved scope and same durable idempotency path. The following facade contracts share the public DTOs and scope checks:

| Facade entry | Input | Output |
| --- | --- | --- |
| A2A request | exactly one structured InvestigationRequest data part | own durable task ID and accepted status; terminal advisory InvestigationView |
| A2A get/cancel | own task ID, reason code for cancel | current scoped task state; cancellation request until confirmed |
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
| Registry | draft/validate/review/enable/stop, secret rotation | same actor approval, unknown descriptor, invalid config/schema, revoke during work |
| Intake | signed fixture, valid batch, heartbeat, single receipt | malformed/oversized input, bad signature, duplicate/gap/conflict, secret canary, commit/ack crash |
| Poll/checkpoint | bounded paging, stable resume | outage, throttle, old lease, restart, credential rotation |
| Case + agents | C0/B0/B1 first using ADK/A2A, durable sessions, advisory gaps | cross-zone/cross-tenant, invalid refs, stale evidence, cancellation, no unapproved mutation |
| Notifications | dedup logical delivery, reviewed report | endpoint rejected, revoked subscriber, no leaked fields, failed ack, DLQ |
| Provider conformance | each fixture and normalization version | missing field, unsupported schema, cursor invalid, revoked scope, saturation |
| CI/CD and collectors | SARIF/JSON import/export and OTLP fixtures | artifact mismatch, redaction, duplicate delivery, overload/backpressure |
| A2A/MCP facade | scoped case request/read, interoperable test clients | caller tries internal roles, arbitrary tool, unapproved skill, stale/cancelled task |
| Compose/Helm | local rehearsal, upgrade, manifest validate, restore | network isolation, wrong profile, absent secrets, failover, migration mismatch |

Use unit tests with fake clock/token/source and synthetic data; contract snapshots; disposable PostgreSQL with real transactions/concurrency/RLS; in-process API test client; offline ADK/A2A SDK probes; provider emulator/recorded sanitized fixtures; isolated integration and failure/recovery exercises; independent security and privacy review. No production network during routine CI. Start with make docs/check/smoke/pre-commit. Runtime work must include make integration on a disposable cluster and package verification. Benchmarks establish throughput, lag and fairness baselines; measure false positives using labeled synthetic evidence. Every component must pass scope and negative tests before enablement, then G1–G7 and separately approved single-source read-only staging qualification. Refer to [implementation plan](../.superpowers/plans/2027-01-02-integration-platform.md) for order and [roadmap](roadmap.md) for existing issue dependencies. All interfaces in this document require implementation and compatibility review; no issue closes from a design-only PR.
