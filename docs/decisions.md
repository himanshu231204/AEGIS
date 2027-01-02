# Architecture decision log

[High-level design](high-level-design.md) · [Roadmap](roadmap.md)

## 2027-01-01 · Initial design baseline

These are proposed engineering defaults. They do not authorize production access or indicate that software is running.

| ID | Decision | Rationale and trade-off |
| --- | --- | --- |
| D01 | Start with real, read-only telemetry and an expected asset list | No historical report is needed. Enrollment gaps remain visible and limit coverage. |
| D02 | Keep immediate protection local and use Google ADK for asynchronous investigation | Local enforcement survives model outages. Agent-assisted decisions may arrive later. |
| D03 | Share a case service across incidents and vulnerability remediation | Both need evidence and ownership. Each retains independent closure criteria. |
| D04 | Separate proposal, authorization, execution and verification | An agent cannot approve its own request. Additional checks introduce latency for consequential changes. |
| D05 | Begin with PostgreSQL and a modular control plane. D10 supersedes D05 for agent deployment and delegation. | Reduces operating complexity. Revisit queue design when measured throughput or recovery needs exceed capacity. |
| D06 | Isolate agent security evaluation from live response | Repeatable tests can use sanitized evidence without granting production privileges. |
| D07 | Preserve Apache 2.0 and keep operational safeguards in deployment policy | The repository license and an operator’s authorization to change infrastructure serve different purposes. |

## 2027-01-01 · D08 · Proposed tool responsibilities

Keep detection evidence, model assessment, change execution and verification separate. Reuse the organization's provider and release pipeline before adding another service. The [tool guide](tools.md) illustrates host and repository workflows. The first connector still depends on available coverage. No integration is enabled by this decision.

## 2027-01-01 · D09 · Accepted three-team design

[Blue investigates live incidents, Purple coordinates remediation and Red evaluates controls in isolation](teams.md). Separate identities and queues prevent a test result from triggering a production action. The extra handoff requires explicit evidence links and independent verification. This decision defines responsibilities and grants no infrastructure access.

## 2027-01-01 · D10 · Required ADK and A2A architecture

Use Google ADK strictly above 2.0 and A2A for all agent handoffs. D10 explicitly supersedes D05 wherever the modular application could imply local delegation. Each of the 17 roles must expose its own authenticated A2A skill, including C0 → B0 → B1. A uniform boundary preserves caller identity, task cancellation, audit and lease checks even when roles share a host. D05 still applies to shared control-plane modules and PostgreSQL. The [role design](low-level-design.md) proposes Python ADK 2.17.1 and the [transport profile](a2a.md) proposes A2A 1.0 with SDK 1.x. Explicit task boundaries add latency and require durable task storage. Confirm interoperability before locking dependencies.

## 2027-01-01 · D11 · Separate PostgreSQL deployments

Use the [PostgreSQL baseline](database.md) with common task and session tables and mutually exclusive operations and lab migrations. Composite tenant keys protect references. Shared identifiers across the broker are limited to opaque transfer tokens. Separate deployments require independent recovery and migration testing.

## 2027-01-01 · D12 · Private FastAPI and MCP contract adapters

Keep A2A as the peer protocol. Private FastAPI operations validate the data inside a received task. MCP uses the same registry for tool visibility and invocation checks. Generate separate [operations and lab schemas](api.md) from Pydantic. Agent and tool tokens have separate audiences. Service-owned policy, execution and transport adapters remain deployment work.

## 2027-01-01 · D13 · Proposed decision harness

Use a deterministic advisory decision for the first read-only workflow. Compare reviewed changes in paired isolated replays and read-only shadow runs. Defer a learned ranking model until independently labeled evidence supports it. See the [evaluation design](decision-harness.md). No permissions or runtime behavior change.

## 2027-01-01 · D14 · Evaluation and type-safe decisions

Replace the prior RAG evaluation candidate in D13’s [harness](decision-harness.md) with a proposed Google ADK Eval and self-hosted Langfuse pilot. Deterministic assertions own release gates. Model advisory outcomes as distinct validated types. Defer learned ranking until independent labels are available. The pilot requires integration testing and separate telemetry approval.

## 2027-01-02 · D15 · TypeSafe AI Jev clarification

The requested decision model is TypeSafe AI’s Jev. D14’s Pydantic validation and evaluation stack remain separate responsibilities. [Pilot Jev Choice](decision-harness.md) in shadow mode against the existing rules. External inference is disabled pending approval. This proposal grants no execution authority.

## 2027-01-02 · D16 · Provider-independent model routing

Use [LiteLLM](model-routing.md) for ADK chat models. Separate provider selection from role definitions and keep the Jev pilot on its typed interface. Enforce data boundaries on every fallback. Gateway deployment and compatibility tests are pending.

## 2027-01-02 · D17 · Google ADK across the agent lifecycle

Google ADK for Python is the framework for all 17 roles. Use its workflows, Runner, tools, callbacks, session and memory interfaces, A2A integration and evaluation facilities by default. Document a concrete gap before introducing a custom extension. Use DatabaseSessionService with PostgreSQL as the baseline for [issue #1](https://github.com/himanshu231204/mutex-ai/issues/1). This supersedes the earlier custom session adapter plan. Retain independent policy checks, mutex-ai case records, LiteLLM routing and separate lab credentials.

## 2027-01-02 · D18 · Proposed context and memory boundaries

Use [task-scoped context](context-memory.md) with native ADK sessions. Start with explicit evidence and authorized playbook reads. Defer cross-case semantic recall until scoped retrieval, revocation and privacy tests pass. Keep agent handoffs limited to typed A2A artifacts.

## 2027-01-02 · D19 · Accepted · ADK Graph Workflows

Use [ADK Graph Workflows](graph-workflows.md) as the central orchestration mechanism. C0, B0, P0 and R0 are the four coordinators for 13 specialist roles. R0 remains isolated behind the lab broker. All peer calls use A2A. Select branches per task. Local gates distinguish skipped work from missing evidence and keep join behavior explicit. This design changes no grants.

## 2027-01-02 · D20 · Accepted configuration-driven agent factory

Use the [ADK package layout](agent-layout.md) with separate discovery roots, one instruction file per role and a shared factory outside both roots. The registry owns grants. Workflow instructions describe deterministic requirements. Only LLM roles receive model prompts.

## 2027-01-02 · D21 · Accepted mandatory layered controls

Use [App plugins and independent gateways](agent-safety.md) at each A2A service. Treat thread limits as local resource controls. Enforce revocation, leases and aggregate budgets across workers. The guarded factory requires all six plugins. Tests use a local model double. Independent production enforcement remains a release gate.

## 2027-01-02 · D22 · PostgreSQL-backed policy decisions

Use a [shared policy service](policy.md) for both ADK callbacks and gateway checks. Tenant-scoped transactions reserve task and revision budgets together with audit records. Emergency stops invalidate outstanding grants. Network cancellation and downstream enforcement remain independent responsibilities.

## 2027-01-02 · D23 · Distributed execution supervisor

Use the [PostgreSQL supervisor](supervisor.md) for all 17 roles. A separate message broker would require coordinating queue state and policy commits. Sharing the policy transaction keeps claim limits and cancellations consistent across processes at the cost of serializing short decisions per tenant. Retried handlers must account for earlier effects.

## 2027-01-02 · D24 · Remote cancellation and transaction-local effects

Use [A2A cancellation and fenced PostgreSQL publication](distributed-execution.md). A cancellation request can race a commit. Serialize both through the same tenant transaction. Publishing the result, receipt and domain change together avoids a gap between an independent reservation and confirmation. Separate systems still need their own deduplication and reconciliation.

## 2027-01-02 · D25 · Reproducible local runtime

Use [uv and a checked-in lockfile](development.md) for Python 3.12. Independently installed direct requirements allowed transitive drift. Pin Google ADK 2.17.1 with its A2A extra and A2A SDK 1.4.1. The offline interoperability test connects ADK's A2aAgentExecutor to SDK REST routes because the default to_a2a helper exposes JSON-RPC. D10 still governs every production handoff. This probe grants no production permissions.

Use two local PostgreSQL clusters to exercise isolation. Record SQL checksums transactionally and reject unmanaged schemas. Provider credentials and telemetry exporters remain disabled by default.

## 2027-01-02 · D26 · Documentation and qualification

Keep the [handbook](README.md) next to the code and validate tracked local references and setting names offline. An external documentation service would introduce credentials and network dependencies into contributor checks. Review external references and operational claims manually. [Release evidence](production-readiness.md) stays separate from the documentation check. A passing check cannot approve deployment.

## 2027-01-02 · D27 · Typed observations in read results

Every domain read tool returns observations with an evidence reference, normalized kind and time. References alone could not tell B1 whether a sign-in failed. Returning provider text would expose credentials and injected instructions to the model. Consumers of [the MCP contract](api.md) must add this required field.

## 2027-01-02 · D28 · Recoverable tool denials

A denied model tool call returns a [fixed result](agent-safety.md#denied-tool-calls), and the third ends the run. Ending on the first mistake discarded valid investigations. Unlimited retries would allow probing. Lost authority, audit failure and credential content still end the run. This refines D21. References in a proposed call are checked at tool.request and the gateway, no longer at model.result. Tool and response schemas in a model request are also excluded. Their field names were read as references, so the policy service refused every request that offered a read tool.

## 2027-01-02 · D29 · Slots reserved for delegated work

Each claim [leaves room for its delegation chain](supervisor.md#slots-reserved-for-children). Releasing a waiting parent's slot would need durable suspend and resume, which does not exist. Reservation lowers the maximum number of concurrent roots. The default run budget is now three, so each allowed attempt can run.

## 2027-01-02 · D30 · Work pinned to its revision

Started work [finishes on its revision](policy.md#budget-and-revocation-semantics) after a newer one is committed. Canceling it on every change could prevent an investigation from finishing. The trade-off is that running work may use older evidence for up to its remaining deadline. Superseded work cannot publish, and its proposals cannot be authorized. Urgent changes need an explicit policy.stop.

## 2027-01-02 · D31 · Case service

A deterministic [case service](case-service.md) owns correlation, revisions, C0 admission and closure. It batches evidence while an investigation runs. D32 records its implementation.

## 2027-01-02 · D32 · Case service implementation

The [case service](case-service.md) is a library over the policy and supervisor transactions, not a new process or dependency. Correlation reads events by arrival number, because scanning by time grew with history and exceeded the statement limit during a flood. Admission is one transaction, so the partial state that the design expected to reconcile cannot occur. A case covers one asset and rule. Automatic revisions are limited, and every outcome goes to a person. The trade-off is that correlation shares the tenant lock with safety checks.

## 2027-01-02 · D33 · Renamed from AEGIS to mutex-ai

The name `aegis` is already used on PyPI. The project, repository and distribution are now `mutex-ai`, and the Python package is `mutex_ai` instead of `aegis_runtime`. There is no compatibility package because nothing has been released. Update imports and commands to `mutex_ai`.

These identifiers keep the old prefix: the `aegis` and `aegis_meta` schemas, `aegis.tenant_id`, `AEGIS_*` settings, the `.aegis` directory, `aegis.v1` and the role skill IDs, token audiences and telemetry names. Applied migrations are checksummed, and the rest are shared with deployed settings or peers. Renaming them was rejected for this change because it needs a data migration and a coordinated contract version. Affected documents: [configuration](configuration-reference.md), [database](database.md) and [A2A](a2a.md).

## 2027-01-02 · D34 · Installable package and trusted publishing

The distribution ships one top-level package, `mutex_ai`. The contracts moved to `mutex_ai.contracts` because a top-level `contracts` package could collide with other distributions. The registry, model routes, role instructions, migrations and seeds stay in their reviewed locations and are copied into the wheel as `mutex_ai/_data`. An installed copy reads `.env` and `.mutex-ai` from the working directory, never from site-packages.

Moving the data files into the package was rejected because it would change every handbook link for no runtime benefit. Stored PyPI tokens were rejected in favor of trusted publishing. Exact dependency pins are kept, so the package needs its own environment. Affected documents: [release process](release-process.md) and [API contracts](api.md).

## 2027-01-02 · D35 · Local Compose project and databases renamed

The local Compose project is now `mutex-ai-dev` instead of `aegis-dev`. Its databases are `mutex_ai_operations` and `mutex_ai_lab`, owned by `mutex_ai_owner`. This supersedes the part of D33 that kept the old names. The `aegis` schema inside each database is unchanged. Compose prefixes containers, networks and volumes with the project name, so the next `make dev` creates new, empty databases. They hold only synthetic tenants. The old volumes are kept until a developer removes them. See [development](development.md).

## 2027-01-02 · D36 · Old name removed everywhere

The owner asked for the old name to be removed everywhere. The schemas are now `mutex_ai` and `mutex_ai_meta`, settings use `MUTEX_AI_` and the local directory is `.mutex-ai`. The tenant setting, contract and skill IDs, token audiences and telemetry names use `mutex_ai`. This supersedes the rest of D33.

The existing migrations were edited in place. This is a one-time exception to the append-only rule, accepted because nothing has been released or deployed. A forward migration was rejected because it would keep the old name in the migration history. Append-only applies again from here.

The trade-off is that migration checksums change. A database created before this change has no upgrade path and must be recreated. Local databases already start empty under D35. A signed connector export or token issued with the old IDs must be reissued. Affected documents: [configuration](configuration-reference.md), [database](database.md), [development](development.md) and [A2A](a2a.md).

## 2027-01-02 · D37 · Tag push starts the release

Pushing a `v*` tag is the single action that starts a release. Starting it when a release pull request merges was rejected, because publishing should be a separate, deliberate step and merge access should not create tags. The changelog section is used for both the tag message and the GitHub Release, so the notes are reviewed in the release pull request.

The `pypi` environment has no required reviewer, so a pushed tag publishes once the checks pass. The full CI run, the version match, the commit on main and the release notes are all checked first, and only `v*` tags can use the environment. The trade-off is that anyone who can push a tag can publish, and a mistaken tag can only be stopped by canceling the run. Add a required reviewer before granting write access to more people. Affected documents: [release process](release-process.md) and [RELEASE.md](../RELEASE.md).

## 2027-01-02 · D38 · Proposed shared Integration Platform

Prefer a standalone customer-facing integration gateway with a versioned REST contract and thin SDK/CLI, over embedding the runtime in each application or introducing independent privileged APIs per connector. Share tenant-scoped enrollment, deterministic normalization, durable receipts, source health, reviewed output and outbox delivery across ten modes. Reuse the existing case service, policy, supervisor, guarded ADK roles and A2A routes. External A2A/MCP are narrow facades, not direct internal agents; preserve the isolated lab. The [HLD](integration-platform-hld.md), [LLD](integration-platform-lld.md) and [plan](https://github.com/himanshu231204/mutex-ai/blob/0f372b4e65b7bf2b5ada4aaf5f5bf760e7bcfa0e/.superpowers/plans/2027-01-02-integration-platform.md) define the proposed interfaces. New adapters, public contracts and deployment infrastructure remain unimplemented and require qualification; no grants change.

Design review settled these points. Only the identity slice is a v1 contract. Event writers hold the tenant lock, while public reads do not. Sources that cannot keep a counter deduplicate by delivery ID and give up gap detection. Only events are evidence until a reviewed schema change. An investigation request joins the one open case for its asset and rule, and cancelling it does not stop shared work. Case reviews and customer reports get their own tables, because approvals authorizes actions and exports releases lab fixtures. The client is a separate package, mutex_ai_client.

## 2027-01-02 · D39 · Case list reads without the tenant lock

CaseService.list_cases() is the first use of Policy.read(), a read-only, repeatable-read transaction with the same tenant context and timeouts as Policy.tx() but no tenant lock. This applies the read path chosen in D38 to an internal read. Migration 007 adds indexes by state and by asset, so the list does not scan closed history.

Keeping the lock was rejected because a slow list could delay heartbeats and policy stops. The trade-off is that a list can return data under a permission revoked during the call. Use Policy.read() only for informational results, never to authorize a write. Affected documents: [case service](case-service.md) and [database](database.md).

## Unresolved before deployment

| Decision | Owner role | Needed by |
| --- | --- | --- |
| Asset register, initial provider, tenant boundary and freshness thresholds | Service owner | First connection |
| Model endpoint, redaction rules, residency and retention | Security and privacy leads | First inference |
| On-call routing, availability objectives and restore targets | Operations lead | Live monitoring |
| Approval matrix, permitted playbooks and rollback authority | Change owner | First production write |

## Maintaining this record

For each material design change, add a dated entry with the decision, alternatives considered, trade-offs and affected documents. Mark superseded decisions by ID. Update the [design](high-level-design.md), [runbooks](operations.md) and [delivery plan](roadmap.md) in the same change when they are affected. Keep credentials, private incident data and raw conversation transcripts out of the public repository.
