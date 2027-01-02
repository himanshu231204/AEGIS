---
name: qa-release-quality-gate
description: >-
  Use when collecting development verification evidence or assessing release readiness; never authorizes publishing, tags, merge or operational access.
---

# Collect quality-gate evidence

1. Read AGENTS.md, docs/production-readiness.md, docs/release-process.md and docs/testing-strategy.md. Identify immutable commit/artifact, requested scope, required G1–G7 evidence and independent reviewers.
2. From a synced trusted checkout without a local .env or database/failover opt-ins, run make qa. It reports exit codes for make check, make smoke and pre-commit only; read raw test summaries for exclusions and skips. If unavailable, use verify-change manually and report equivalent evidence.
3. Run make package when preparing an artifact, dependency audit according to approved dependency-network policy, and qa-integration-test only with a verified disposable cluster. Assess benchmark, recovery, scenario and security evidence independently; do not fabricate qualification.
4. Record commit, commands, actual statuses, counts, excluded/blocked checks, artifact digest where applicable, reviewers, residual risks and rollback trigger. A dirty checkout is development evidence only. Any gate other than pass blocks that applicable scope.
5. Reuse prepare-release for candidate preparation. Never grant live access, approve a release, merge, tag or publish. Only explicitly authorized actions may follow a review.
