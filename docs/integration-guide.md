# Integrating mutex-ai with your infrastructure

This guide is for platform engineers, security engineers and service owners adopting mutex-ai alongside an existing application, identity service, cloud account or network. It explains the integration boundary, a reproducible local evaluation and the proposed path to a qualified read-only deployment.

> **Availability:** mutex-ai 0.1.0a1 is a published developer preview; supported use remains offline and local development. Today you can run the offline ADK/A2A probe, local PostgreSQL services, policy and connector integration tests. A hosted agent fleet, live source scheduler, provider-specific adapters and production installer are still being developed. No supported production API key, hosted endpoint or general-purpose agent installation command exists yet. See the [release gates](production-readiness.md).

The proposed [Integration Platform HLD](integration-platform-hld.md) and [LLD](integration-platform-lld.md) expand this guide into a shared adoption architecture: REST, SDK, CLI, webhook, connector, collector, CI/CD, external A2A/MCP, Compose and Helm interfaces. They are future designs and do not change the local-only availability below.

## Choose your integration

The intended deployment is a separate security service connected to telemetry you authorize. Your application keeps its existing authentication, authorization, rate limiting, endpoint controls and incident response systems. mutex-ai analyzes evidence and returns scoped findings to a human or case-management service.

| Your environment | First candidate data | Intended analyst | Availability |
| --- | --- | --- | --- |
| Application or identity service | Normalized sign-in outcomes and heartbeats | B1 Identity | Signed local file collector and evidence reader implemented. Live exporter and scheduler pending |
| Linux, Windows or containers | Authorized endpoint and workload inventory exports | B2 Workloads | Planned |
| Web APIs and internal networks | Sanitized flow summaries, gateway metrics and service health | B3 Network | Planned |
| AWS, Azure, Google Cloud or Kubernetes | Resource inventory, existing finding records and approved advisory references | B4 Exposure | Planned |
| CI/CD and release management | Artifact identifiers, change receipts and deployment health observations | Purple Team | Planned |
| Security regression environment | Reviewed synthetic fixtures and expected policy outcomes | Red Team | Isolated workflow planned |

Neither deployment of an application SDK nor installation of an agent on every host is required by the initial signed-file design. Specific future connectors may require a collector, service account or approved integration on the monitored system.

## Integration architecture

```mermaid
flowchart TD
    S[Your application or identity service] --> E[Trusted read-only exporter]
    E --> F[Signed normalized batch]
    F --> C[mutex-ai collector]
    C --> D[(Operations PostgreSQL)]
    D --> G[Authorized case service]
    G --> B[C0 and Blue via A2A]
    B --> P[Human review or case system]
    X[Reviewed synthetic package] --> L[Separate lab deployment]
```

This is the intended integration topology. The signed-file ingestion and evidence store exist; the [case service](case-service.md) can admit C0 tasks, but the agents that run them remain pending. Keep operations and lab credentials, databases and network access separate. Only the approved broker may transfer reviewed synthetic packages into the lab. Do not expose agent cards or internal tool APIs to the public internet.

## Step 1 — Prepare an integration record

Before any connection, the responsible service owner documents:

- Tenant, environment, asset list, owner and explicit authorization for the proposed read scope.
- Source name, approved fields, expected events, heartbeat interval and data-retention policy.
- Source identity, collector identity, network destination and revocation contact.
- Reviewer, escalation route, operational objectives and rollback owner.
- Approved model routing policy and permitted data regions, or a requirement to remain offline.

Use this fictional record as a starting point for a private change request.

| Field | Example |
| --- | --- |
| Environment | Isolated staging environment |
| Asset | login-api-demo |
| Source | idp-login-demo |
| Read permissions | Sign-in outcomes and timestamps only |
| Prohibited access | User passwords, session tokens, administrator credentials and asset writes |
| Freshness | 60-second illustrative threshold, subject to owner review |
| External inference | Disabled |
| Expected result | A normalized sign-in observation with an evidence reference |
| Disconnect behavior | Coverage becomes stale and the reviewer is notified |
| Approval | Named service owner and security reviewer, before live qualification |

Keep actual identifiers and credentials in approved private configuration. See [data governance](data-governance.md) and [credential lifecycle](secrets-management.md).

## Step 2 — Install and check the current development build

Use a trusted Git checkout with Python 3.12, uv, GNU Make, OpenSSL and Docker Compose v2.

```sh
git clone https://github.com/himanshu231204/mutex-ai.git
cd mutex-ai
make setup
make docs
make smoke
```

No model key is required. The last command validates the offline settings and runs the ADK/A2A interoperability probe. This probe uses a test workflow and does not expose a running agent service.

Start both local development databases if working on the runtime:

```sh
make dev
make status
```

The operations and lab databases are bound to loopback ports 55431 and 55432. Local Compose starts databases only. It does not launch production agents. See [development](development.md) and the [configuration reference](configuration-reference.md). Never bind these databases to a public interface.

## Step 3 — Rehearse the identity integration locally

The [connector tests](../tests/integration/test_connectors.py) create fictional tenants, source IDs, signatures, events and task grants. They exercise the real signed-file collector and scoped evidence reader. Run them on a separate disposable PostgreSQL instance using the following POSIX shell block. It requires Docker and an unused loopback port 55433. Do not use your development or production database as the test administrator DSN.

```sh
(
  set -eu
  name="mutex-ai-connector-test-$(openssl rand -hex 6)"
  pw="$(openssl rand -hex 24)"
  trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
  docker run -d --name "$name" -p 127.0.0.1:55433:5432 \
    -e POSTGRES_PASSWORD="$pw" postgres:17.12 >/dev/null
  for attempt in $(seq 1 30); do
    if docker exec "$name" pg_isready -h 127.0.0.1 -U postgres; then break; fi
    sleep 2
  done
  docker exec "$name" pg_isready -h 127.0.0.1 -U postgres
  MUTEX_AI_TEST_ADMIN_DSN="host=127.0.0.1 port=55433 dbname=postgres user=postgres password=$pw" \
    uv run --locked python -m unittest tests.integration.test_connectors -v
)
```

Expect the four connector tests to pass without skips:

| Test | What it demonstrates |
| --- | --- |
| Ingest and B1 | Concurrent repeated delivery stores one event. Sensitive input fields are omitted. Only granted, linked and unexpired evidence can be read |
| Heartbeat and disconnect | Unknown coverage becomes fresh, then stale when the source stops reporting. A newer valid heartbeat restores freshness |
| Authentication and binding | Wrong permissions, altered signature, incorrect tenant, source or asset, bad sequence and unsupported version are rejected |
| Atomic rejection and recovery | A conflicting batch leaves committed events intact and coverage stale. Corrected next sequence recovers |

These tests exercise the connector and B1 evidence gateway, without running a full live C0 → B0 → B1 agent investigation. For whole-suite qualification, follow [testing strategy](testing-strategy.md).

## Step 4 — Design your read-only exporter

For a future approved pilot, place an exporter on the source side or use an existing authorized service that can produce the signed-file format. It should receive only the minimum necessary source permissions. The collector mounts the export directory read-only, validates the signature and schema, and normalizes the events before storage.

The [connector contract](connector-manager.md) defines the exact wire format, source enrollment, HMAC key and sequence requirements. A minimal fictional batch looks like this before signing:

```json
{
  "version": 1,
  "tenant_id": "10000000-0000-4000-8000-000000000001",
  "source_id": "20000000-0000-4000-8000-000000000002",
  "asset_id": "30000000-0000-4000-8000-000000000003",
  "sequence": 1,
  "heartbeat": "2027-01-02T10:00:00Z",
  "events": [
    {
      "event_id": "demo-01",
      "observed_at": "2027-01-02T09:59:50Z",
      "outcome": "failure",
      "reason": "Invalid password"
    }
  ]
}
```

The IDs and timestamps are illustrative. Use registered identifiers and current UTC timestamps in a disposable rehearsal. The complete file starts with a lowercase hexadecimal HMAC-SHA256 of the exact JSON bytes followed by a newline and the JSON bytes. Use a distinct key per source. Do not send secrets, raw authorization headers or session tokens. Empty event arrays are permitted as a heartbeat. Keep each file within 262144 bytes and each batch within 100 events.

The exporter must wait for the collector's durable sequence acknowledgement before replacing the batch. A retry of an acknowledged sequence must use the original bytes. Use atomically replaced regular files and the trusted collector configuration. A custom scheduler, authenticated publisher, retention jobs and operational monitoring still need qualification before live use.

### Permissions and ownership

| Identity | Scope |
| --- | --- |
| Source exporter | Read only approved source metadata. Sign only its own stream |
| Enrollment operator | connector.enroll, with permission to register the approved source and asset |
| Collector | connector.poll for its registered source UUID, with limited database rights |
| Case service | Admit scoped tasks, link evidence to the current immutable case revision and allocate narrower grants |
| B1 | identity.read against the allocated asset, evidence references and time window |
| Human reviewer | Review observations and gaps through the authorized case system |

Avoid shared administrator credentials. Never pass the export signing key, raw source credentials or database owner credentials to an agent. The [policy](policy.md) and [tool gateway](api.md) remain separate enforcement points.

## Step 5 — Connect the agent workflow when available

The planned first workflow starts with an authorized case event. The case service admits the task, links the evidence and calls C0. Every peer delegation uses authenticated A2A HTTP+JSON. Each role executes in its own guarded ADK app. MCP is used for typed tool access.

```mermaid
sequenceDiagram
    participant S as Case service
    participant C as C0
    participant B as B0
    participant I as B1
    S->>C: Scoped case via A2A
    C->>B: Investigation via A2A
    B->>I: Identity slice via A2A
    I->>I: Authorized MCP evidence read
    I-->>B: Evidence-backed observation
    B-->>C: Assessment or explicit gaps
    C-->>S: Advisory disposition
```

Use [A2A payloads](a2a.md) and the [API/MCP contracts](api.md) for application interfaces. Do not treat the message examples as deployable public endpoints. The private SendMessage transport, role-specific graphs and native ADK PostgreSQL sessions are tracked in the [contributor backlog](contributor-backlog.md).

Once implemented, the receiving application should retain the case ID, immutable revision, task ID, trace ID, evidence references, status and review decision. It should reconcile retries by the stable logical job key. Do not copy another agent's session or treat an advisory disposition as authority to change the monitored system.

For model configuration, start offline. LiteLLM routing is planned and will require approved model aliases, allowed regions, retention boundaries and task budgets. Provider credentials belong to the private gateway. See [model routing](model-routing.md).

## Step 6 — Qualify a single source before expanding

Once the runtime and deployment artifacts are available, obtain authorization for one read-only staging source and record a revision-bound qualification report. The remaining deployment gates must be closed before a production pilot.

| Acceptance check | Expected outcome |
| --- | --- |
| Scope | An unregistered asset, peer or tenant is rejected |
| Integrity | A modified batch cannot enter the evidence store |
| Duplicates | Repeated delivery has one logical effect |
| Data handling | Synthetic secret canaries cannot appear in logs, prompts or stored normalized evidence |
| Freshness | A disconnected source produces an explicit coverage gap and operator alert |
| Agent handoffs | The C0 → B0 → B1 chain uses A2A and returns traceable evidence |
| Recovery | Restart resumes committed state without duplicate effects or stale leases |
| Read-only | No asset mutation is possible through the integration |
| Review | A human receives a grounded assessment or an explicit incomplete result within agreed objectives |

Record passed, failed, blocked and skipped checks separately using [production readiness](production-readiness.md). A green local test is useful evidence but cannot qualify a live provider. Require the accountable owners and an independent reviewer before expanding scope. Future remediation execution is a separately approved release with rollback and P3 verification.

## Step 7 — Pause, disconnect and recover

For local testing, stop development services with `make down`. The disposable test block removes only its own test container.

For a future authorized deployment, the operator should suspend scheduled collection, revoke the specific source grant, revoke relevant workload access and cancel affected tasks. Keep the integration's last committed sequence and receipt history for reconciliation. Confirm stale coverage is visible and no new evidence is admitted from the disconnected source. Apply retention and deletion rules with the data owner.

If the integration has exposed secrets or crossed a tenant boundary, follow [incident response](incident-response.md). Re-enrollment or resumption requires fresh authorization, validated credentials, a synthetic smoke test and an approved recovery decision.

## Integration roadmap

Follow [M03](https://github.com/himanshu231204/mutex-ai/milestone/3) for A2A transport, [M05](https://github.com/himanshu231204/mutex-ai/milestone/5) for the first identity workflow, [M06](https://github.com/himanshu231204/mutex-ai/milestone/6) for read-only coverage and [M10](https://github.com/himanshu231204/mutex-ai/milestone/10) for release qualification. Use [support](../.github/SUPPORT.md) for questions and [private disclosure](../SECURITY.md) for sensitive findings. Do not include actual infrastructure identifiers or raw telemetry in public issues.
