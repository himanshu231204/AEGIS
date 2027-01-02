"""Read-only sign-in export ingestion. Only normalized facts enter PostgreSQL."""

import asyncio
import hashlib
import hmac
import os
import stat
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .contracts.gateway import Failure
from .contracts.models import Record, Ref, Time
from .contracts.tools import TOOLS
from .policy import one, permitted, record
from .safety import SIGNIN_DIAGNOSTIC

MAX_BYTES = 262144
PROVIDER = "signin-v1"


class SignIn(BaseModel):
    # Unrecognized provider fields (including credentials) are discarded.
    model_config = ConfigDict(extra="ignore", strict=True)
    event_id: Ref
    observed_at: Time
    outcome: Literal["success", "failure"]
    reason: str = Field(default="", max_length=2048, repr=False)

    def normalized(self):
        # Never copy arbitrary provider text into evidence or agent context.
        if self.outcome == "failure" and SIGNIN_DIAGNOSTIC.fullmatch(self.reason):
            return "signin.invalid_password"
        return "signin." + self.outcome


class Batch(Record):
    version: int = Field(ge=1, le=1)
    tenant_id: UUID
    source_id: UUID
    asset_id: UUID
    sequence: int = Field(ge=1, le=2**63 - 1)
    heartbeat: Time
    events: list[SignIn] = Field(max_length=100)


@dataclass(frozen=True)
class SignedFile:
    source: UUID
    path: Path
    key: bytes = field(repr=False)

    def read(self):
        if len(self.key) < 32:
            raise ValueError("key")
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("file")
            data = stream.read(MAX_BYTES + 1)
        mac, _, payload = data.partition(b"\n")
        if len(data) > MAX_BYTES or not hmac.compare_digest(
            mac, hmac.digest(self.key, payload, "sha256").hex().encode()
        ):
            raise ValueError("signature")
        return Batch.model_validate_json(payload), hashlib.sha256(payload).hexdigest()


class Rejected(Exception):
    """Fixed reason only. Validation errors can contain untrusted secrets."""


class ConnectorManager:
    def __init__(self, policy, actor):
        if policy.zone != "operations":
            raise ValueError("operations only")
        self.policy = policy
        self.tid = policy.tenant
        self.actor = UUID(str(actor))

    def enroll(self, asset_key, owner, criticality, source_key, interval=60):
        if type(interval) is not int or not 1 <= interval <= 86400:
            raise ValueError("interval")
        with self.policy.tx() as c:
            if not permitted(c, self.actor, "connector.enroll"):
                raise PermissionError("enrollment denied")
            c.execute(
                """INSERT INTO assets(tenant_id,external_key,owner,criticality) VALUES(%s,%s,%s,%s)
                ON CONFLICT DO NOTHING""",
                (self.tid, asset_key, owner, criticality),
            )
            asset = one(
                c,
                "SELECT id FROM assets WHERE tenant_id=%s AND external_key=%s AND owner=%s AND criticality=%s",
                self.tid,
                asset_key,
                owner,
                criticality,
            )
            if not asset:
                raise ValueError("asset registration conflict")
            source = one(
                c,
                """INSERT INTO sources(tenant_id,provider,external_key)
                VALUES(%s,%s,%s) RETURNING id""",
                self.tid,
                PROVIDER,
                source_key,
            )["id"]
            c.execute(
                """INSERT INTO coverage(tenant_id,asset,source,expected_interval)
                VALUES(%s,%s,%s,make_interval(secs=>%s))""",
                (self.tid, asset["id"], source, interval),
            )
            record(c, self.tid, self.actor, None, "connector.enrolled", str(source))
            return asset["id"], source

    def _binding(self, c, source):
        if not permitted(c, self.actor, "connector.poll:" + str(source)):
            raise PermissionError("source denied")
        c.execute(
            """SELECT v.asset,v.heartbeat,v.expected_interval,s.cursor_value,clock_timestamp() AS observed
            FROM sources s JOIN coverage v ON (s.tenant_id,s.id)=(v.tenant_id,v.source)
            WHERE s.tenant_id=%s AND s.id=%s AND s.provider=%s FOR UPDATE OF s,v""",
            (self.tid, source, PROVIDER),
        )
        rows = c.fetchall()
        if len(rows) != 1:
            raise PermissionError("invalid source binding")
        return rows[0]

    def poll(self, adapter, retention: timedelta):
        if retention <= timedelta(0):
            raise ValueError("retention")
        source = adapter.source
        with self.policy.tx() as c:
            cursor = self._binding(c, source)["cursor_value"]
        # No DB lock during file access. Never log parser exceptions or provider strings.
        try:
            batch, digest = adapter.read()
            return self._apply(batch, digest, source, retention)
        except OSError:
            code = "unavailable"
        except (ValueError, ValidationError, OverflowError, Rejected):
            code = "invalid_batch"
        with self.policy.tx() as c:
            if self._binding(c, source)["cursor_value"] == cursor:
                c.execute(
                    "UPDATE coverage SET last_error=%s WHERE tenant_id=%s AND source=%s",
                    (code, self.tid, source),
                )
                record(c, self.tid, self.actor, None, "connector." + code, str(source))
        raise Rejected(code)

    def _apply(self, b, digest, source, retention):
        with self.policy.tx() as c:
            row = self._binding(c, source)
            if (b.tenant_id, b.source_id, b.asset_id) != (
                self.tid,
                source,
                row["asset"],
            ):
                raise Rejected()
            cursor = f"{b.sequence}:{digest}"
            if cursor == row["cursor_value"]:
                return []
            previous = int((row["cursor_value"] or "0").split(":")[0])
            beat = datetime.fromisoformat(b.heartbeat)
            if (
                b.sequence != previous + 1
                or beat > row["observed"]
                or (row["heartbeat"] and beat <= row["heartbeat"])
            ):
                raise Rejected()
            evidence = []
            for event in b.events:
                when = datetime.fromisoformat(event.observed_at)
                if when > beat or when + retention <= row["observed"]:
                    raise Rejected()
                kind = event.normalized()
                key = hashlib.sha256(event.event_id.encode()).hexdigest()
                item = one(
                    c,
                    """INSERT INTO events(tenant_id,asset,source,external_key,observed_at,kind)
                    VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
                    self.tid,
                    b.asset_id,
                    source,
                    key,
                    when,
                    kind,
                )
                if not item:
                    if not one(
                        c,
                        """SELECT 1 FROM events WHERE tenant_id=%s AND asset=%s AND source=%s
                        AND external_key=%s AND observed_at=%s AND kind=%s""",
                        self.tid,
                        b.asset_id,
                        source,
                        key,
                        when,
                        kind,
                    ):
                        raise Rejected()
                    continue
                ref = "ev-" + uuid4().hex
                fingerprint = hashlib.sha256(
                    f"{b.asset_id}|{source}|{key}|{when.isoformat()}|{kind}".encode()
                ).hexdigest()
                c.execute(
                    """INSERT INTO evidence(tenant_id,event,object_ref,digest,retain_until)
                    VALUES(%s,%s,%s,%s,%s)""",
                    (self.tid, item["id"], ref, fingerprint, when + retention),
                )
                evidence.append(ref)
            c.execute(
                "UPDATE sources SET cursor_value=%s WHERE tenant_id=%s AND id=%s",
                (cursor, self.tid, source),
            )
            c.execute(
                """UPDATE coverage SET heartbeat=%s,last_error=NULL WHERE tenant_id=%s AND source=%s""",
                (beat, self.tid, source),
            )
            record(c, self.tid, self.actor, None, "connector.accepted", str(source))
            return evidence

    def coverage(self, source):
        with self.policy.tx() as c:
            self._binding(c, source)
            return one(
                c,
                """SELECT heartbeat,last_error,CASE
              WHEN last_error IS NOT NULL THEN 'stale'
              WHEN heartbeat IS NULL THEN 'unknown'
              WHEN heartbeat+expected_interval<=clock_timestamp() THEN 'stale'
              ELSE 'fresh' END AS freshness FROM coverage WHERE tenant_id=%s AND source=%s""",
                self.tid,
                source,
            )


def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


class IdentityReader:
    """B1 read port for the authenticated Gateway, bound to a trusted time window."""

    def __init__(self, authority, source, start, end):
        if (
            authority.policy.zone != "operations"
            or not start.tzinfo
            or not end.tzinfo
            or start >= end
        ):
            raise ValueError("window or zone")
        self.auth, self.source, self.start, self.end = authority, source, start, end

    async def __call__(self, grant, operation, data):
        if operation != "tool:identity.read" or grant.sub != "B1":
            raise Failure(403)
        args = TOOLS["identity.read"][1].model_validate(data)
        if args.cursor is not None:
            raise Failure(422)
        return await asyncio.to_thread(self._read, grant, args)

    def _read(self, grant, args):
        auth = self.auth
        tid = auth.policy.tenant
        with auth.policy.tx() as c:
            if not auth._decide(
                c,
                "prepare",
                {
                    "operation": "tool:identity.read",
                    "tool": "identity.read",
                    "data": args.model_dump(),
                },
                token=grant,
            ):
                raise Failure(403)
            binding = one(
                c,
                """SELECT v.asset,v.heartbeat, CASE
                WHEN v.last_error IS NOT NULL THEN 'stale'
                WHEN v.heartbeat IS NULL THEN 'unknown'
                WHEN v.heartbeat+v.expected_interval<=clock_timestamp() THEN 'stale'
                ELSE 'fresh' END AS freshness
                FROM coverage v JOIN sources s ON (v.tenant_id,v.source)=(s.tenant_id,s.id)
                WHERE v.tenant_id=%s AND v.source=%s AND s.provider=%s AND v.asset::text=%s""",
                tid,
                self.source,
                PROVIDER,
                args.assetRef,
            )
            if not binding:
                raise Failure(403)
            c.execute(
                """SELECT e.object_ref,i.kind,i.observed_at FROM evidence e JOIN events i ON (e.tenant_id,e.event)=(i.tenant_id,i.id)
                JOIN case_evidence ce ON (ce.tenant_id,ce.evidence_id)=(e.tenant_id,e.id)
                JOIN tasks t ON (t.tenant_id,t.rev)=(ce.tenant_id,ce.rev)
                JOIN execution_grants g ON (g.tenant_id,g.task)=(t.tenant_id,t.id)
                WHERE t.tenant_id=%s AND t.id=%s AND i.asset=%s AND i.source=%s
                AND i.observed_at>=%s AND i.observed_at<%s AND e.retain_until>clock_timestamp()
                AND e.object_ref=ANY(g.resources)
                ORDER BY i.observed_at DESC,i.id LIMIT %s""",
                (
                    tid,
                    auth.task,
                    binding["asset"],
                    self.source,
                    self.start,
                    self.end,
                    args.limit,
                ),
            )
            rows = c.fetchall()
            beat = binding["heartbeat"]
            return {
                "evidenceRefs": [r["object_ref"] for r in rows],
                "observations": [
                    {
                        "evidenceRef": r["object_ref"],
                        "kind": r["kind"],
                        "observedAt": utc(r["observed_at"]),
                    }
                    for r in rows
                ],
                "freshness": binding["freshness"],
                "asOf": utc(beat) if beat else None,
                "nextCursor": None,
            }
