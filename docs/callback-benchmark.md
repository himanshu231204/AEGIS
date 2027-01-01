# PostgreSQL callback cost

[Benchmark](../tests/benchmark_callbacks.py) · [Policy service](policy.md) · [Guard implementation](../aegis_runtime/safety.py)

On 2 January 2027 the final local run completed 1,300 guarded callbacks across 50 synthetic investigations. Each callback waited for authorization and a separate audit transaction. The slowest investigation spent 540.98 ms on these checks, about 0.90% of the proposed 60-second investigation deadline. No callback timed out. Keep both checks enabled.

| Simultaneous investigations in one tenant | Investigations | Callbacks | Callback p95 | Callback max | Investigation p95 | Investigation max |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 260 | 3.99 ms | 6.65 ms | 79.46 ms | 79.46 ms |
| 4 | 40 | 1,040 | 17.31 ms | 58.88 ms | 538.85 ms | 540.98 ms |

## Method

Python 3.12.16, Google ADK 2.17.1, psycopg 3.3.11 and PostgreSQL 17.12 ran on one host over loopback. The pool allowed eight connections. The benchmark used one operations tenant, ten batches per concurrency level and independent work revisions. It allowed twelve worker slots to hold four C0 → B0 → B1 task trees. Each revision had a shared budget of three runs. The benchmark creates real grants, leases and sessions in PostgreSQL.

Each investigation exercises Controls.check sequentially for six C0 callbacks, six B0 callbacks and fourteen B1 callbacks. B1 includes two model request/result pairs, one tool request/result pair and two additional events. The synthetic payload includes 1 KiB of text. A monotonic clock measures wall time including thread dispatch, serialization, lock waits, policy queries, budget updates, audit inserts and commits. The benchmark checks the hook audit count and enforces a 60-second batch deadline. Each authorization and audit call retains its separate two-second timeout. Percentiles use nearest rank.

This isolates the callback cost. It excludes task setup, actual model inference, A2A transport, source reads, ADK session persistence and real tool execution. A local policy measurement cannot establish the end-to-end service objective. The per-tenant lock makes same-tenant concurrency important. Repeat with production latency and expected peak load before changing the lock or pool. Treat any timeout or missing audit as a failed benchmark.

## Reproduce

Install the [runtime dependencies](../aegis_runtime/requirements.txt) and set AEGIS_TEST_ADMIN_DSN for a disposable PostgreSQL cluster with permission to create databases and roles. Never use production. The test skips without both settings.

```bash
AEGIS_BENCHMARK=1 python -m unittest discover -s tests -p benchmark_callbacks.py -v
```

Record the database version, host placement, pool limits, number of samples and any timeouts alongside measurements. Compare results across runs before setting a latency target.
