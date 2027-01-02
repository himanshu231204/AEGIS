# Integration Platform · design review

Status: proposed, pending review of the design PR. The maintainer requested a complete HLD and LLD covering the ten integration modes already discussed. This file records scope and review criteria; the handbook is the canonical engineering specification.

- [High-level design](../../docs/integration-platform-hld.md): user journeys, system and trust boundaries, integration portfolio, deployment choices and acceptance gates.
- [Low-level design](../../docs/integration-platform-lld.md): proposed modules, public DTOs and API, connector and delivery contracts, persistence and failure semantics, provider catalog, SDK/CLI/AI facades and tests.
- [Implementation plan](../plans/2027-01-02-integration-platform.md): sequenced work, dependencies and exit tests.

## Decision alternatives

A library embedded in each customer's app would make adoption language-dependent and widen the runtime boundary. A separate bespoke API per connector would duplicate policy, schemas and reliability work. Prefer a standalone integration gateway and one versioned external contract with thin SDKs, CLI and protocol adapters. Reuse PostgreSQL transactions and the current case service; consider a standalone broker only after load evidence. Reuse existing telemetry/scanner outputs and narrowly scoped connectors instead of adding arbitrary execution capabilities.

## Review criteria

All ten modes have a contract and qualification path. Preserve the 17-agent Google ADK roster; peer calls remain A2A, not public REST or direct SDK invocations. Retain operations/lab separation and the existing policy/supervisor. Specify customer-visible health, consent, authorization, revocation, idempotency, recovery and data minimization. No production activation, new dependencies, API implementation, version bump or release in this documentation PR. Any live deployment remains blocked by the existing release gates.

Open questions: exact connector provider order after identity, thin SDK distribution name/versioning, per-tenant capacity and retry/retention targets, organization identity provisioning and managed-service eligibility. Resolve against approved staging constraints during implementation; none creates a production grant.
