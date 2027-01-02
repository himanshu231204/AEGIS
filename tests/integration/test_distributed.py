import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from mutex_ai.cancellation import CancelClient, Endpoint, cancellation_app
from mutex_ai.contracts.gateway import Failure, Gateway
from mutex_ai.contracts.models import AGENTS
from mutex_ai.effects import TransactionalPorts, checkpoint, publish_prepared
from tests.support.failover_worker import ARGS, identity
from tests.support.worker import WorkerCase


class DistributedTests(WorkerCase):
    def test_host_loss_after_commit(self):
        self.setup_zone()
        task = self.job(resources=["checkpoint"])
        host = os.getenv("MUTEX_AI_FAILOVER_SSH")
        cmd = (
            [
                "ssh",
                "-oBatchMode=yes",
                "-oStrictHostKeyChecking=yes",
                "--",
                host,
                "mutex-ai-failover-worker",
            ]
            if host
            else [sys.executable, "-m", "tests.support.failover_worker"]
        )
        child = subprocess.run(
            cmd,
            input=json.dumps([self.db.info.dbname, str(self.tid), str(self.worker)]),
            text=True,
            stdout=subprocess.PIPE,
            timeout=30,
            check=False,
        )
        self.assertEqual(child.returncode, 42)
        if host:
            self.assertTrue(child.stdout.strip())
            self.assertNotEqual(child.stdout.strip(), socket.gethostname())
        self.assertEqual(self.state(task), "leased")
        time.sleep(3.1)
        new = self.bot.claim(["C0"])
        self.assertEqual((new.task, new.fence), (task, 2))
        port = TransactionalPorts(self.bot, new, "checkpoint", None)
        self.assertEqual(
            port.commit(identity(self.bot, new), "tool:case.route", ARGS),
            {"checkpointRef": "checkpoint"},
        )
        self.assertTrue(self.bot.finish(new, "done"))
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM artifacts").fetchone()[0], 1
        )
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM effect_results").fetchone()[0], 1
        )

    def test_fence_and_replay(self):
        self.setup_zone()
        task = self.job(resources=["checkpoint"])
        lease = self.bot.claim(["C0"])
        token = identity(self.bot, lease)
        port = TransactionalPorts(self.bot, lease, "checkpoint", None)

        def apply(_):
            return port.commit(token, "tool:case.route", ARGS)

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(
                list(pool.map(apply, range(6))), [{"checkpointRef": "checkpoint"}] * 6
            )
        self.assertEqual(
            self.db.execute(
                "SELECT remaining->>'tools' FROM execution_grants"
            ).fetchone()[0],
            "7",
        )
        with self.assertRaises(Failure) as exc:
            port.commit(token, "tool:case.route", {**ARGS, "step": "changed"})
        self.assertEqual(exc.exception.status, 409)
        self.expire(task)
        new = self.bot.claim(["C0"])
        with self.assertRaises(Failure):
            apply(None)
        with self.assertRaises(Failure):
            TransactionalPorts.downstream(self.bot, token, "checkpoint", None)
        fresh = TransactionalPorts.downstream(
            self.bot, identity(self.bot, new), "checkpoint", None
        )
        with self.assertRaises(Failure):
            fresh.commit(token, "tool:case.route", ARGS)
        current = identity(self.bot, new)
        self.ops.cancel(task)
        with self.assertRaises(Failure):
            fresh.commit(current, "tool:case.route", ARGS)

    def test_superseded_work_cannot_publish(self):
        self.setup_zone()
        refs = ["checkpoint", "evidence", "synthetic"]
        root = self.job(resources=refs)
        lead = self.bot.claim(["C0"])
        parent = self.job("P0", root, resources=refs)
        self.job("P4", parent, resources=refs)
        curator = self.bot.claim(["P4"])
        self.db.execute(
            """INSERT INTO revisions(tenant_id,scope,version,snapshot_ref)
            SELECT tenant_id,scope,version+1,'next' FROM revisions"""
        )
        port = TransactionalPorts(self.bot, lead, "checkpoint", None)
        self.assertEqual(
            port.commit(identity(self.bot, lead), "tool:case.route", ARGS),
            {"checkpointRef": "checkpoint"},
        )
        with self.assertRaises(Failure) as exc:
            self.publish(
                curator,
                "fixture.redact",
                "redaction",
                {"evidenceRefs": ["evidence"]},
                {"syntheticRef": "synthetic"},
            )
        self.assertEqual(exc.exception.status, 403)
        self.assertEqual(
            self.db.execute(
                "SELECT count(*) FROM audit WHERE details_ref='superseded'"
            ).fetchone()[0],
            1,
        )

    def test_writer_rollback(self):
        self.setup_zone()
        self.job(resources=["checkpoint"])
        lease = self.bot.claim(["C0"])
        token = identity(self.bot, lease)

        def fail(*args):
            checkpoint(*args)
            raise RuntimeError("lost before commit")

        for name, writer, err in [
            ("checkpoint", fail, RuntimeError),
            ("unauthorized", checkpoint, Failure),
        ]:
            port = TransactionalPorts(
                self.bot, lease, name, None, writers={"case.route": writer}
            )
            with self.assertRaises(err):
                port.commit(token, "tool:case.route", ARGS)
            for table in ("artifacts", "execution_effects", "effect_results"):
                self.assertEqual(
                    self.db.execute("SELECT count(*) FROM " + table).fetchone()[0], 0
                )

    def cancellation(self, zone):
        self.setup_zone(zone)
        signing = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        gateway = Gateway(zone, "test", signing.public_key(), None)
        jobs = {}
        for code in self.roles:
            caller = next(
                (k for k in self.roles if code in AGENTS[k]["delegates"]), None
            )
            task = self.job(code, jobs.get(caller))
            jobs[code] = task
        for code, task in reversed(jobs.items()):
            peer = next(
                (k for k in self.roles if code in AGENTS[k]["delegates"]),
                "case-service" if zone == "operations" else "lab-broker",
            )
            remote = str(uuid4())
            job = self.db.execute(
                "UPDATE tasks SET remote_id=%s,context_id='ctx' WHERE id=%s RETURNING job_key",
                (remote, task),
            ).fetchone()[0]
            jti = self.db.execute(
                "SELECT agent_token FROM execution_grants WHERE task=%s", (task,)
            ).fetchone()[0]
            now = int(time.time())
            claims = {
                "sub": peer,
                "tenant": str(self.tid),
                "zone": zone,
                "scopeRef": "scope",
                "revision": 1,
                "jobId": job,
                "jti": str(jti),
                "scope": "cancel:" + code,
                "iss": "test",
                "aud": "mutex_ai:" + zone + ":cancel",
                "iat": now,
                "nbf": now,
                "exp": now + 60,
            }
            entry = Endpoint(code, "endpoint", "card", "https://agent.test")
            app = cancellation_app(
                self.ops, entry, gateway, lambda request, peer=peer: peer
            )

            async def exercise(
                app=app, entry=entry, claims=claims, remote=remote, task=task
            ):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app)
                ) as http:
                    client = CancelClient.__new__(CancelClient)
                    client.endpoint = entry
                    for override in (
                        {"sub": "wrong"},
                        {"jobId": "wrong"},
                        {"tenant": "wrong"},
                        {"jti": "wrong"},
                        {"scope": "cancel:other"},
                    ):
                        bad = jwt.encode(
                            {**claims, **override}, signing, algorithm="RS256"
                        )
                        with self.assertRaises(Failure):
                            await client._send(http, remote, "ctx", bad)
                    self.assertEqual(self.state(task), "pending")
                    token = jwt.encode(claims, signing, algorithm="RS256")
                    for _ in range(2):
                        reply = await client._send(http, remote, "ctx", token)
                        self.assertEqual(
                            reply["status"]["state"], "TASK_STATE_CANCELED"
                        )

            asyncio.run(exercise())
            self.assertEqual(self.state(task), "canceled")

    def test_operations_cancel(self):
        self.cancellation("operations")

    def test_lab_cancel(self):
        self.cancellation("lab")

    def publish(self, lease, name, key, data, result):
        token = identity(self.bot, lease).model_copy(
            update={
                "zone": self.policy.zone,
                "sub": lease.role,
                "scope": "tool:" + name,
            }
        )
        port = TransactionalPorts(
            self.bot,
            lease,
            key,
            None,
            writers={name: publish_prepared(name, lease.task, data, result)},
        )
        signing = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        gw = Gateway(self.policy.zone, "test", signing.public_key(), port)
        now = int(time.time())
        signed = jwt.encode(
            {
                **token.model_dump(),
                "iss": "test",
                "aud": "mutex_ai:" + self.policy.zone + ":mcp",
                "iat": now,
                "nbf": now,
                "exp": now + 60,
            },
            signing,
            algorithm="RS256",
        )
        for _ in range(2):
            self.assertEqual(
                asyncio.run(gw.call(signed, name, data)).structured_content, result
            )

    def test_fixture_publication(self):
        self.setup_zone()
        refs = ["evidence", "synthetic", "draft"]
        root = self.job(resources=refs)
        parent = self.job("P0", root, resources=refs)
        self.job("P4", parent, resources=refs)
        lease = self.bot.claim(["P4"])
        self.publish(
            lease,
            "fixture.redact",
            "redaction",
            {"evidenceRefs": ["evidence"]},
            {"syntheticRef": "synthetic"},
        )
        self.publish(
            lease,
            "fixture.stage",
            "stage",
            {"syntheticRef": "synthetic"},
            {"draftRef": "draft", "releaseState": "quarantined"},
        )
        self.assertEqual(
            self.db.execute("SELECT draft_ref,released_at FROM exports").fetchall(),
            [("draft", None)],
        )

    def test_lab_trace_publication(self):
        self.setup_zone("lab")
        suite = self.insert(
            "suites(tenant_id,opaque_token,rubric_ref) VALUES(%s,%s,'rubric')", uuid4()
        )
        self.insert(
            "fixtures(tenant_id,suite,fixture_ref,is_control) VALUES(%s,%s,'fixture',false)",
            suite,
        )
        scope = self.db.execute("SELECT scope FROM revisions").fetchone()[0]
        self.insert("runs(tenant_id,scope,suite,seed) VALUES(%s,%s,%s,7)", scope, suite)
        refs = ["fixture", "trace"]
        parent = self.job("R0", resources=refs)
        self.job("R1", parent, resources=refs)
        lease = self.bot.claim(["R1"])
        self.publish(
            lease,
            "mock.run",
            "run",
            {"fixtureRef": "fixture", "seed": 7},
            {"traceRef": "trace", "fixtureRef": "fixture"},
        )
        self.assertEqual(
            self.db.execute("SELECT trace_ref FROM traces").fetchall(), [("trace",)]
        )

    def test_mtls_cancel_live_handler(self):
        import ssl
        from tempfile import TemporaryDirectory

        import uvicorn

        self.setup_zone()
        task = self.job()
        job = self.db.execute(
            "UPDATE tasks SET remote_id='remote',context_id='ctx' WHERE id=%s RETURNING job_key",
            (task,),
        ).fetchone()[0]
        jti = self.db.execute(
            "SELECT agent_token FROM execution_grants WHERE task=%s", (task,)
        ).fetchone()[0]
        signing = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        gateway = Gateway("operations", "test", signing.public_key(), None)
        now = int(time.time())
        token = jwt.encode(
            {
                "sub": "case-service",
                "tenant": str(self.tid),
                "zone": "operations",
                "scopeRef": "scope",
                "revision": 1,
                "jobId": job,
                "jti": str(jti),
                "scope": "cancel:C0",
                "iss": "test",
                "aud": "mutex_ai:operations:cancel",
                "iat": now,
                "nbf": now,
                "exp": now + 60,
            },
            signing,
            algorithm="RS256",
        )

        with TemporaryDirectory() as tmp, socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            entry = Endpoint(
                "C0", "endpoint", "card", f"https://127.0.0.1:{sock.getsockname()[1]}"
            )
            for name in ("server", "client"):
                subprocess.run(
                    [
                        "openssl",
                        "req",
                        "-x509",
                        "-newkey",
                        "rsa:2048",
                        "-nodes",
                        "-days",
                        "1",
                        "-subj",
                        "/CN=" + name,
                        "-addext",
                        "subjectAltName=IP:127.0.0.1",
                        "-keyout",
                        name + ".key",
                        "-out",
                        name + ".crt",
                    ],
                    cwd=tmp,
                    check=True,
                    capture_output=True,
                )
            # This one-peer test listener trusts only the generated client certificate.
            app = cancellation_app(
                self.ops, entry, gateway, lambda request: "case-service"
            )
            server = uvicorn.Server(
                uvicorn.Config(
                    app,
                    log_level="error",
                    ws="none",
                    ssl_keyfile=tmp + "/server.key",
                    ssl_certfile=tmp + "/server.crt",
                    ssl_ca_certs=tmp + "/client.crt",
                    ssl_cert_reqs=ssl.CERT_REQUIRED,
                )
            )
            client = CancelClient(
                entry,
                ca=tmp + "/server.crt",
                cert=tmp + "/client.crt",
                key=tmp + "/client.key",
            )

            async def exercise():
                started = asyncio.Event()

                async def handler(lease, authority):
                    started.set()
                    await asyncio.sleep(12)

                serving = asyncio.create_task(server.serve(sockets=[sock]))
                try:
                    async with asyncio.timeout(8):
                        while not server.started:
                            await asyncio.sleep(0.02)
                        run = asyncio.create_task(self.bot.run_once(["C0"], handler))
                        await started.wait()
                        result = await client.cancel("remote", "ctx", token)
                        self.assertEqual(
                            result["status"]["state"], "TASK_STATE_CANCELED"
                        )
                        self.assertFalse(await run)
                finally:
                    server.should_exit = True
                    await serving

            asyncio.run(exercise())

    def test_expiry_inside_writer(self):
        self.setup_zone()
        self.job(resources=["checkpoint"])
        lease = self.bot.claim(["C0"])
        token = identity(self.bot, lease)

        def expire(c, lease, key, data):
            result = checkpoint(c, lease, key, data)
            c.execute(
                "UPDATE execution_queue SET lease_until=clock_timestamp() WHERE task=%s",
                (lease.task,),
            )
            return result

        ports = TransactionalPorts.downstream(
            self.bot, token, "checkpoint", None, writers={"case.route": expire}
        )
        with self.assertRaises(Failure):
            ports.commit(token, "tool:case.route", ARGS)
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM artifacts").fetchone()[0], 0
        )
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM execution_effects").fetchone()[0], 0
        )
