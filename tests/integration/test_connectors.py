import asyncio
import hmac
import json
import secrets
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from psycopg import sql

from mutex_ai.connectors import (
    ConnectorManager,
    IdentityReader,
    Rejected,
    SignedFile,
)
from mutex_ai.contracts.gateway import Gateway
from mutex_ai.policy import PolicyPorts
from tests.support.worker import WorkerCase


class ConnectorTests(WorkerCase):
    def setUp(self):
        self.setup_zone()
        db = self.db
        db.execute(
            sql.SQL("""GRANT INSERT ON assets,sources,coverage,events,evidence TO {};
            GRANT UPDATE(cursor_value) ON sources TO {};
            GRANT UPDATE(heartbeat,last_error) ON coverage TO {}""").format(
                *[sql.Identifier(db.info.dbname)] * 3
            )
        )
        self.manager = ConnectorManager(self.policy, self.admin)
        self.collector = ConnectorManager(self.policy, self.worker)
        self.grant(self.admin, "connector.enroll")
        self.asset, self.source = self.manager.enroll(
            "login", self.admin, "critical", "identity"
        )
        self.grant(self.worker, "connector.poll:" + str(self.source))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "export"
        self.key = secrets.token_bytes(32)
        self.adapter = SignedFile(self.source, self.path, self.key)
        self.now = datetime.now(UTC) - timedelta(seconds=10)
        self.event = {
            "event_id": "login1",
            "outcome": "failure",
            "reason": "Invalid password: user alice",
            "observed_at": self.stamp(0),
            "password": "canary123",
            "other": {"token": "Bearer canary123"},
        }

    def grant(self, actor, permission):
        self.db.execute(
            "UPDATE roles SET permissions=array_append(permissions,%s) WHERE name=%s",
            (permission, str(actor)),
        )

    def stamp(self, n):
        return (self.now + timedelta(seconds=n)).isoformat().replace("+00:00", "Z")

    def write(self, n=1, **overrides):
        body = json.dumps(
            {
                "version": 1,
                "tenant_id": str(self.tid),
                "asset_id": str(self.asset),
                "source_id": str(self.source),
                "sequence": n,
                "heartbeat": self.stamp(n),
                "events": [self.event],
                **overrides,
            }
        ).encode()
        self.path.write_bytes(
            hmac.digest(self.key, body, "sha256").hex().encode() + b"\n" + body
        )

    def poll(self):
        return self.collector.poll(self.adapter, timedelta(hours=1))

    def status(self):
        return self.collector.coverage(self.source)["freshness"]

    def test_ingest_and_b1(self):
        self.assertEqual(self.status(), "unknown")
        self.write()
        before = self.path.read_bytes()
        with ThreadPoolExecutor(2) as pool:
            refs = [
                ref
                for batch in pool.map(lambda _: self.poll(), range(2))
                for ref in batch
            ]
        self.assertEqual(len(refs), 1)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(self.status(), "fresh")
        self.assertEqual(
            self.db.execute("SELECT kind FROM events").fetchall(),
            [("signin.invalid_password",)],
        )
        for table in ["events", "evidence", "audit"]:
            data = str(self.db.execute("SELECT * FROM " + table).fetchall())
            self.assertNotIn("canary123", data)
            self.assertNotIn("alice", data)
        self.write(2)
        self.assertEqual(self.poll(), [])
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM events").fetchone()[0], 1
        )
        resources = [str(self.asset), *refs]
        c0 = self.job(resources=resources)
        b0 = self.job("B0", c0, resources=resources)
        task = self.job("B1", b0, resources=resources)
        lease = self.bot.claim(["B1"])
        auth = self.bot.authority(lease)
        reader = IdentityReader(
            auth,
            self.source,
            self.now - timedelta(seconds=1),
            self.now + timedelta(seconds=1),
        )
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        gateway = Gateway(
            "operations", "test", private.public_key(), PolicyPorts(auth, reader)
        )
        job, jti = self.db.execute(
            """SELECT job_key,tool_token FROM tasks t JOIN execution_grants g
            ON (t.tenant_id,t.id)=(g.tenant_id,g.task) WHERE t.id=%s""",
            (task,),
        ).fetchone()
        now = int(time.time())
        token = jwt.encode(
            {
                "sub": "B1",
                "tenant": str(self.tid),
                "zone": "operations",
                "scopeRef": "scope",
                "revision": 1,
                "jobId": job,
                "jti": str(jti),
                "scope": "tool:identity.read",
                "iss": "test",
                "aud": "mutex_ai:operations:mcp",
                "iat": now,
                "nbf": now,
                "exp": now + 60,
            },
            private,
            algorithm="RS256",
        )

        def read():
            result = asyncio.run(
                gateway.call(
                    token,
                    "identity.read",
                    {"assetRef": str(self.asset), "cursor": None, "limit": 10},
                )
            )
            self.assertFalse(result.is_error, result.content)
            content = result.structured_content
            self.assertEqual(
                [o["evidenceRef"] for o in content["observations"]],
                content["evidenceRefs"],
            )
            return content

        self.assertEqual(read()["evidenceRefs"], [])
        self.db.execute(
            "INSERT INTO case_evidence(tenant_id,rev,evidence_id) SELECT tenant_id,%s,id FROM evidence",
            (self.rev,),
        )
        self.assertEqual(
            read()["observations"],
            [
                {
                    "evidenceRef": refs[0],
                    "kind": "signin.invalid_password",
                    "observedAt": self.stamp(0),
                }
            ],
        )
        self.db.execute("UPDATE evidence SET retain_until=now()")
        self.assertEqual(read()["observations"], [])

    def test_heartbeat_without_events_and_disconnect(self):
        self.write(events=[])
        self.assertEqual(self.poll(), [])
        self.assertEqual(self.status(), "fresh")
        self.db.execute("UPDATE coverage SET expected_interval=interval '1 second'")
        self.assertEqual(self.poll(), [])
        self.assertEqual(self.status(), "stale")
        self.path.unlink()
        with self.assertRaisesRegex(Rejected, "unavailable"):
            self.poll()
        self.assertEqual(self.status(), "stale")
        self.write(
            2, events=[], heartbeat=datetime.now(UTC).isoformat().replace("+00:00", "Z")
        )
        self.poll()
        self.assertEqual(self.status(), "fresh")

    def test_authentication_and_binding(self):
        with self.assertRaises(PermissionError):
            self.collector.enroll("other", self.admin, "low", "other")
        with self.assertRaises(PermissionError):
            self.manager.poll(self.adapter, timedelta(hours=1))
        self.write()
        self.path.write_bytes(self.path.read_bytes() + b" ")
        with self.assertRaisesRegex(Rejected, "invalid_batch"):
            self.poll()
        for field in ("tenant_id", "source_id", "asset_id"):
            self.write(**{field: str(uuid4())})
            with self.assertRaises(Rejected):
                self.poll()
        self.write(3)
        with self.assertRaises(Rejected):
            self.poll()
        self.write(version=2)
        with self.assertRaises(Rejected):
            self.poll()
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM events").fetchone()[0], 0
        )
        self.assertIsNone(
            self.db.execute("SELECT cursor_value FROM sources").fetchone()[0]
        )

    def test_atomic_rejection_and_recovery(self):
        self.write()
        self.poll()
        self.write(
            2,
            events=[
                {**self.event, "event_id": "new"},
                {**self.event, "outcome": "success"},
            ],
        )
        with self.assertRaises(Rejected):
            self.poll()
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM events").fetchone()[0], 1
        )
        self.assertEqual(self.status(), "stale")
        self.write(
            2,
            events=[{**self.event, "event_id": "new", "reason": "password=canary123"}],
        )
        self.assertEqual(len(self.poll()), 1)
        self.assertEqual(self.status(), "fresh")
        self.write(1)
        with self.assertRaises(Rejected):
            self.poll()
