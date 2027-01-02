# Read-only connector manager

[Implementation](../aegis_runtime/connectors.py) · [Integration tests](../tests/test_connectors.py) · [Coverage milestone](roadmap.md)

Stage 1 accepts signed sign-in batches from a local export mounted read-only. An existing identity service or approved exporter produces the file. No live provider account is configured. This deterministic service runs outside the 17-agent roster. Google ADK and A2A remain mandatory for the subsequent C0 → B0 → B1 investigation.

For an adopter walkthrough and disposable test procedure, see the [integration guide](integration-guide.md).

## Ownership and enrollment

Use the operations database with [tenant-scoped policy transactions](policy.md) and the existing [inventory and evidence tables](../db/002_operations.sql). No new migration is needed. Use a non-owner database role without BYPASSRLS. Keep agent identities separate from collector credentials.

| Caller | Authority | Additional database access |
| --- | --- | --- |
| Operator | connector.enroll | Read assets, insert assets, sources and coverage, insert audit |
| Collector | connector.poll:SOURCE_UUID | Read sources, coverage and events. Insert events, evidence and audit. Update only sources.cursor_value and coverage.heartbeat and last_error |
| B1 gateway | Current lease, authorized identity.read and scoped tool JWT | Read sources, coverage, events, evidence and case_evidence alongside normal policy reads |

Both enrollment and collection also require membership and role reads. Assign actor IDs from authenticated service identities. The source owner supplies the asset key, owner principal, criticality, heartbeat interval and approved retention. Enroll one source per asset stream. Reusing an asset requires the same owner and criticality. Duplicate source keys fail enrollment. Store the returned IDs in trusted deployment configuration.

```python
from pathlib import Path
from aegis_runtime.connectors import ConnectorManager, SignedFile, IdentityReader
from aegis_runtime.policy import PolicyPorts

operator = ConnectorManager(policy, operator_id)
asset, source = operator.enroll("login-api", owner_id, "high", "idp-login", interval=60)

# After granting the collector connector.poll:<source UUID>
collector = ConnectorManager(policy, collector_id)
adapter = SignedFile(source, Path("/mnt/identity/batch"), source_key_bytes)
refs = collector.poll(adapter, approved_retention)
status = collector.coverage(source)

# The admission service links reviewed evidence to the current revision first.
reader = IdentityReader(authority, source, window_start, window_end)
ports = PolicyPorts(authority, reader)
```

Use this port only for the identity.read operation behind the [authenticated gateway](api.md). The collector never grants evidence access. The case service records case_evidence links and includes the asset UUID and approved evidence references in the task and parent grants. The reader intersects the task's pinned revision membership, asset, source, grant resources, retention and the trusted half-open UTC time window. B1 receives the newest requested references with freshness and heartbeat time. Each reference has an observation with its normalized kind and observed time. Kinds are signin.success, signin.failure and signin.invalid_password. Usernames and provider text are never stored or returned. This first adapter supports a single page, up to 100 records, with a null cursor. Narrow the window for larger investigations.

## Export format and processing

Provision a distinct random HMAC key of at least 32 bytes per source in the secret manager. Only the trusted publisher and collector have the key. Pin the file path under an operator-owned directory. Keep keys, paths, tenant configuration and actor identity outside model input. The publisher writes a temporary file and atomically renames it into place. The first line is lowercase hexadecimal HMAC-SHA256 over the exact remaining JSON bytes, separated by one LF. The entire file must fit within 262144 bytes.

Example payload with illustrative IDs and timestamps follows. Replace IDs with enrolled values and supply current UTC times.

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
      "event_id": "evt-42",
      "observed_at": "2027-01-02T09:59:50Z",
      "outcome": "failure",
      "reason": "Invalid password: user alice"
    }
  ]
}
```

1. Poll from a trusted background scheduler at an interval shorter than the freshness threshold. Use a worker thread from an async host. The adapter opens only a regular file for reading and refuses symlinks at the final path. Signature and schema validation run outside the database lock.
2. Recheck collector permission and the tenant, source and asset binding in the commit transaction. Sequence starts at 1. Each new batch advances by one and has a strictly newer heartbeat no later than database time. Send at most 100 events with success or failure outcomes. An empty batch is a heartbeat.
3. Project events into signin.success, signin.failure or signin.invalid_password. Hash external event IDs. Discard free text, usernames, unknown event fields and credentials. Store only normalized metadata, opaque evidence references, digests and retention deadlines. No raw log reaches the agent. The upstream exporter owns raw-data retention.
4. Commit events, evidence, heartbeat, cursor and audit together. A byte-identical retry leaves the heartbeat unchanged. A repeated event ID must agree on normalized kind, time and asset. Conflicts roll back the batch. Acknowledge from the durable sequence in sources.cursor_value before replacing the export. Recover evidence references from the database if the response is lost.
5. Poll failures mark coverage stale with a fixed error code. Missing files are unavailable. Invalid signatures, gaps, malformed input and mismatches are invalid_batch. Hold the rejected export upstream for review and retry the expected sequence after correction. A missing heartbeat starts unknown. A silent stream becomes stale once its expected interval elapses, even without a new poll. Only a new valid heartbeat restores freshness. Treat stale or unknown coverage as insufficient evidence.

A manager instance never schedules its own polls or purges retained data. Deploy a scheduler, retention jobs that respect legal holds and an authenticated publisher before live use. Disabling a source requires revoking its poll permission, stopping the scheduler and monitoring the resulting coverage gap.
