---
name: a2a-contract-change
description: >-
  Update authenticated A2A 1.0 and typed MCP/API contracts without weakening identity, fencing or validation.
---

# Change an A2A or tool contract

1. Read docs/a2a.md, docs/api.md, docs/policy.md, docs/supervisor.md and docs/distributed-execution.md.
2. Keep peer calls on authenticated A2A 1.0 HTTP+JSON, pinned agent cards and documented routes. Validate caller identity, tenant, task grant, revision, lease and budget independently of model output.
3. Preserve typed request/response schemas, error handling, idempotency, cancellation and recovery semantics. Assume duplicated or delayed messages; do not claim exactly-once effects without the existing fencing and persistence checks.
4. Regenerate contracts with make contracts. Review generated diffs and document compatibility changes.
5. Test authorized calls and denied peers, invalid schema, stale leases, duplicate deliveries and cancellation as applicable. Never target an operational endpoint from a test.
