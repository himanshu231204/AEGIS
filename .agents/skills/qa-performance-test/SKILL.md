---
name: qa-performance-test
description: >-
  Use when measuring mutex-ai callback overhead, concurrency, throughput or failure behavior without changing security controls.
---

# Measure performance safely

1. Read AGENTS.md, docs/callback-benchmark.md, docs/slo-sla.md and docs/testing-strategy.md. State the question, baseline revision, sample size, workload, concurrency, timeout and proposed threshold before running.
2. Use synthetic workloads. For existing callback benchmarks require an independently verified disposable MUTEX_AI_TEST_ADMIN_DSN, then run make benchmark. Never test a live or operational database or external endpoint.
3. Record p50/p95/max only where actually measured, counts, timeouts, hardware/database placement, pool/configuration limits, fixture size and concurrency. Compare the identical workload with baseline and report uncertainty; small samples cannot establish an SLO.
4. Check audit counts, policy outcomes and effect safety alongside timing. Investigate failed runs; do not disable callbacks, authorization, rate limits or isolation to improve latency.
5. Callback cost is not end-to-end service latency. Independent-host recovery, capacity and real model/source latency require separate reviewed experiments. Mark unavailable infrastructure or missing data as blocked.
