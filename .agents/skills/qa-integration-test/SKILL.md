---
name: qa-integration-test
description: >-
  Use when verifying PostgreSQL, ADK, A2A, MCP or connector interoperability and recovery in a disposable mutex-ai environment.
---

# Verify integration behavior

1. Read AGENTS.md, docs/testing-strategy.md, the relevant contract and docs/integration-platform-lld.md. Use only approved synthetic input and authorized local doubles. Start with make contracts and make smoke for offline interoperability.
2. Build a traceable positive and negative matrix: schema, scope, identity, grants, cancellation, duplicate delivery, stale revision/lease, interrupted commit, audit and retry as applicable. Preserve all guarded ADK roles and peer routes; never bypass authorization.
3. For PostgreSQL read docs/development.md. Require explicit confirmation that MUTEX_AI_TEST_ADMIN_DSN points to a disposable cluster independent of development or operations databases. Do not inspect, print or copy credentials. If unavailable, report integration blocked; do not attempt connections or provision infrastructure without approval.
4. Run make integration only with that independently verified disposable DSN. Capture exit status, test counts, skips, both zones and regression evidence. Never count a subprocess failover simulation as independent-host evidence.
5. Do not exercise live connectors, real accounts or network targets. The first-party package and design documents do not authorize a live pilot.
