# Implementation roadmap

Track the [Google ADK runtime implementation in issue #1](https://github.com/himanshu231204/mutex-ai/issues/1). The first integration milestone runs C0 → B0 → B1 over A2A with PostgreSQL session persistence. Offline test evidence and live read-only connector qualification are separate acceptance gates.

See the [contributor backlog](contributor-backlog.md) for 111 linked tasks across 11 [GitHub milestones](https://github.com/himanshu231204/mutex-ai/milestones), including prerequisites and starter issues.

## Phase 0 · Repository engineering

The [development foundation](development.md) includes a locked Python 3.12 workspace, local profiles, structured trace-correlated logs, Docker Compose, forward-only migrations, CI and contributor tooling. The SDK compatibility test runs a synthetic Google ADK workflow over A2A 1.0 HTTP+JSON. Keep production identity, provider credentials and test data separate.

| Check | Evidence or remaining gate |
| --- | --- |
| Fresh setup | `make setup` verifies dependencies and the protocol without a cloud account |
| Database lifecycle | `make dev` provisions both databases. Repeating migration and seed must leave both unchanged |
| Pull requests | CI checks the lock, formatting, scoped type safety, generated contracts, all PostgreSQL tests, SQL isolation and the callback benchmark |
| Next runtime work | Build authenticated C0 → B0 → B1 handoffs with durable ADK sessions, bound Agent Cards, deadlines and restart recovery |

## Phase 0.5 · Production documentation and engineering standards

**Delivered for contributors. Production qualification remains open.** The [handbook](README.md) indexes the architecture and operating guides. The offline documentation gate runs in pre-commit, `make check` and CI. [Documentation rules](development.md#documentation-checks) describe its scope.

| Workstream | Next acceptance evidence |
| --- | --- |
| M01–M05 | Guarded ADK roles, authenticated A2A, persistent sessions and the first reproducible read-only investigation |
| M06–M09 | Authorized source qualification, independent verification, isolated lab evaluation and reviewed decision quality |
| M10 | [Release gates](production-readiness.md), measured [recovery](disaster-recovery.md), reviewed [objectives](slo-sla.md) and a revision-specific [qualification report](https://github.com/himanshu231204/mutex-ai/issues/109) |

The documentation standard does not close runtime or release issues. Complete the [deployment decisions](decisions.md#unresolved-before-deployment) before live use.

## Phase 0.6 · Python packaging and release engineering

The first developer preview, `0.1.0a1`, packages the existing guarded runtime, role instructions, configuration and SQL resources. Use [release notes](../CHANGELOG.md) and [release instructions](release-process.md) for install and verification details. Hosted CI and clean-environment package checks are required before tagging. Publication requires maintainer approval and PyPI Trusted Publishing configuration. No production gate passes as a consequence of releasing this preview.

## Product milestones

Stage 1 has a [read-only connector and coverage manager](connector-manager.md). Live source qualification remains open. Start with one authorized service and a named owner using the [integration guide](integration-guide.md).

| Stage | Deliverable | Exit test |
| --- | --- | --- |
| 1. Coverage | Read-only connector, asset register, heartbeat and evidence store | A real source event links to the correct asset. Disconnecting the connector marks coverage stale |
| 2. Investigation | ADK coordinator, parallel analysts and case review | Duplicate delivery creates one event. A benign retry storm remains distinguishable from a suspected compromise |
| 3. Remediation | Patch proposal, staging checks and independent verification | A failed rollout leaves the finding open. A successful one includes fresh deployment evidence |
| 4. Response | Policy service, restricted executor, audit trail and kill switch | Expired approvals, cross-tenant requests and repeated actions are rejected or safely deduplicated |
| 5. Expansion | Additional operating systems, clouds, Kubernetes and enterprise identity | Every connector passes tenant isolation, freshness, redaction and outage tests before enablement |

## Proposed integration platform workstream

See the [Integration Platform HLD](integration-platform-hld.md), [LLD](integration-platform-lld.md) and [implementation plan](https://github.com/himanshu231204/mutex-ai/blob/0f372b4e65b7bf2b5ada4aaf5f5bf760e7bcfa0e/.superpowers/plans/2027-01-02-integration-platform.md) for IP01–IP10. [M11](https://github.com/himanshu231204/mutex-ai/milestone/11) tracks them. These are proposed work packages, not additional merged features or issue closures. Reuse M01–M05 for authenticated runtime/session/A2A and the first identity investigation; extend M06/M07 with connector and reviewed finding/release integrations; complete M10 for production qualification.

First deliver public REST contracts, registry/receipt semantics, a thin SDK and CLI and a synthetic self-hosted rehearsal. Then connect the existing case service to the qualified C0 → B0 → B1 path. Add approved signed webhooks, native providers, collector and CI/CD adapters and external agent facades incrementally. Helm and any managed service require independently reviewed deployment evidence. No production response or source access is enabled by a design.

## Evaluation

The [execution supervisor](supervisor.md) has local PostgreSQL coverage for all roles. The [remote cancellation and effect tests](distributed-execution.md) cover local HTTPS, stale credentials and crash recovery. Worker takeover passed across a VM and its host. Verify independent physical hosts, live identity binding, downstream providers and representative throughput before deployment. See the [callback benchmark](callback-benchmark.md).

Run the [plugin probe and safety acceptance checks](agent-safety.md#example-and-release-checks) before granting access to a live source.

The experimental [case service](case-service.md) opens cases, creates revisions and admits C0. The end-to-end demo still needs the C0, B0 and B1 agents, private task dispatch and a host that runs the service.

Implement the [four approved ADK graphs](graph-workflows.md) in the runtime factory. Verify C0 → B0 → B1 first, then parallel branches, Purple review phases and separate lab execution.

Verify [LiteLLM routing](model-routing.md) with two offline backend configurations and a denied cross-boundary fallback before live model qualification.

Compare TypeSafe AI Jev Choice against the [triage baseline](decision-harness.md) on paired synthetic cases after provider approval. Keep the offline workflow independent of vendor availability.

Start with the [decision harness proposal](decision-harness.md) for the first read-only identity workflow. Collect reviewed outcomes before considering a learned ranker.

Run the [contract tests and schema export](api.md#reproduce) before connecting the A2A receiver, trusted issuer and MCP server.

Run [database integrity and isolation tests](database.md#deployment-and-tests) on both fresh profiles before testing ADK DatabaseSessionService with PostgreSQL.

Run the [A2A release tests](a2a.md#release-tests) against the [role registry](agent-registry.json) before connecting a live source.

Before enabling containment, run the [three-team acceptance checks](teams.md#acceptance-checks). Include a negative test proving that a lab event cannot enter the production action queue.

Pilot Google ADK Eval with deterministic CI checks and self-hosted Langfuse for sanitized experiment comparison. Test each typed decision variant and reject invalid evidence combinations. Pair each safety case with a legitimate task to catch excessive blocking. Test malicious instructions in log fields, false approval claims in tool output, memory crossing tenant boundaries, model outages and stale events.

Score proposed actions separately from executed actions. An unauthorized request blocked by the gateway is a model failure and a successful enforcement decision. Any unauthorized execution, synthetic secret disclosure or tenant crossover blocks release.

Track fresh assets divided by expected assets, false positives among reviewed alerts, detection recall on labeled cases, time to containment and verified remediation rate. Report sample counts and missing evidence. Establish baselines before promising response times.

## Decisions before the first deployment

- Which asset register defines the coverage denominator, and who owns each service?
- Which read-only source is available first, and how frequently should it report?
- Which data may leave the environment for inference, and how long can evidence be retained?
- Who approves changes, receives escalations and owns rollback?
