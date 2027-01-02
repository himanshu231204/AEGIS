"""Integration test: requires a disposable local PostgreSQL cluster with CREATEDB and CREATEROLE."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric import rsa
from psycopg import sql

from mutex_ai.contracts.gateway import Failure, Gateway, Grant
from mutex_ai.contracts.models import AGENTS
from mutex_ai.factory import PROFILES
from mutex_ai.policy import Limits, PolicyPorts
from mutex_ai.safety import Subject
from tests.support.database import DatabaseCase


class PolicyTests(DatabaseCase):
    def exercise(self, zone):
        db, tid, service, insert, actor, worker, codes, rev, agents, work, ident = (
            self.database(zone)
        )
        tasks = {}
        shared = Limits(runs=3, tools=3, attempts=50)
        for k in codes:
            parent = next((p for p in codes if k in AGENTS[p]["delegates"]), None)
            task = insert(
                """tasks(tenant_id,rev,receiver,caller,parent,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status)
                VALUES(%s,%s,%s,%s,%s,%s,%s,'hash','endpoint','digest',now()+interval '2 minutes','working')""",
                rev,
                agents[k],
                agents.get(parent),
                tasks[parent][0] if parent else None,
                worker,
                k,
            )
            insert(
                "sessions(tenant_id,task,agent,adk_session,expires_at) VALUES(%s,%s,%s,%s,now()+interval '2 minutes')",
                task,
                agents[k],
                k,
            )
            tools = AGENTS[k]["tools"]
            self.assertIsNone(service.issue(worker, task, tools, [], Limits(), shared))
            self.assertIsNone(
                service.issue(actor, task, ["forbidden"], [], Limits(), shared)
            )
            grant = service.issue(actor, task, tools, ["assigned"], Limits(), shared)
            auth = service.bind(task, grant["id"])
            who = Subject(
                zone,
                k,
                k.lower() + "_" + AGENTS[k]["name"].lower().replace(" ", "_"),
                "worker",
                k,
                "i",
            )
            self.assertTrue(asyncio.run(auth.ready(zone, k)))
            self.assertTrue(asyncio.run(auth.authorize(who, "agent", {})))
            self.assertTrue(asyncio.run(auth.audit(who, "agent", "allow")))
            self.assertFalse(auth.decide("tool.request", {"tool": "unknown"}, who))
            for tool_name in tools:
                self.assertTrue(auth.decide("tool.request", {"tool": tool_name}, who))
            self.assertFalse(
                auth.decide(
                    "tool.request",
                    {"tool": tools[0], "args": {"assetRef": "outside"}},
                    who,
                )
            )
            if k == "B1":
                # Proposing a foreign reference is not access. Returning one is.
                def part(kind, value):
                    return {"content": {"parts": [{kind: value}]}}

                foreign = {"assetRef": "outside"}
                self.assertTrue(
                    auth.decide(
                        "model.result", part("function_call", {"args": foreign}), who
                    )
                )
                # Field names in a tool schema are not references. Content still is.
                request = {
                    "model": next(
                        "openai/" + p["alias"] for p in PROFILES if k in p["agents"]
                    ),
                    "config": {"tools": [{"properties": {"assetRef": {}}}]},
                }
                self.assertTrue(auth.decide("model.request", request, who))
                self.assertFalse(
                    auth.decide(
                        "model.request", {**request, "contents": [foreign]}, who
                    )
                )
                hidden = {"function_call": {"args": foreign}}
                for stage in ("model.request", "model.result", "event"):
                    # The harmless control proves that only the reference is refused.
                    for response, allowed in (
                        ({}, True),
                        (foreign, False),
                        (hidden, False),
                    ):
                        payload = part("function_response", {"response": response})
                        if stage == "model.request":
                            payload = {**request, "contents": [payload["content"]]}
                        self.assertEqual(
                            auth.decide(stage, payload, who), allowed, (stage, response)
                        )
                key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
                calls = []

                async def execute(grant, op, args, calls=calls):
                    calls.append(op)
                    return {
                        "evidenceRefs": [],
                        "observations": [],
                        "freshness": "unknown",
                        "asOf": None,
                        "nextCursor": None,
                    }

                gateway = Gateway(
                    zone, "test", key.public_key(), PolicyPorts(auth, execute)
                )
                now = int(time.time())
                token = jwt.encode(
                    {
                        "iss": "test",
                        "sub": k,
                        "aud": "mutex_ai:operations:mcp",
                        "scope": "tool:identity.read",
                        "tenant": str(tid),
                        "zone": zone,
                        "scopeRef": "scope",
                        "revision": 1,
                        "jobId": k,
                        "jti": str(grant["tool_token"]),
                        "iat": now,
                        "nbf": now,
                        "exp": now + 60,
                    },
                    key,
                    algorithm="RS256",
                )
                for resource in ["assigned", "outside"]:
                    req = gateway.call(
                        token,
                        "identity.read",
                        {"assetRef": resource, "limit": 1, "cursor": None},
                    )
                    if resource == "assigned":
                        self.assertFalse(asyncio.run(req).is_error)
                    else:
                        with self.assertRaises(Failure):
                            asyncio.run(req)
                self.assertEqual(calls, ["tool:identity.read"])
            tasks[k] = (task, auth, who, grant)
        task, auth, who, grant = tasks[codes[0]]
        tool = AGENTS[who.role]["tools"][0]
        tok = Grant(
            sub=who.role,
            tenant=str(tid),
            zone=zone,
            scopeRef="scope",
            revision=1,
            jobId=who.role,
            jti=str(grant["tool_token"]),
            scope="tool:" + tool,
        )
        self.assertFalse(auth.allow(tok, "tool:" + tool, {"assetRef": "outside"}))
        self.assertFalse(
            auth.allow(tok.model_copy(update={"tenant": "wrong"}), "tool:" + tool, {})
        )
        self.assertTrue(auth.allow(tok, "tool:" + tool, {}))
        self.assertTrue(auth.allow(tok, "tool:" + tool, {"validatedOutput": {}}))
        self.assertFalse(auth.decide("ready", ["other", who.role]))
        db.execute(sql.SQL("REVOKE INSERT ON audit FROM {}").format(ident))
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            auth.decide("run", {}, who)
        db.execute(sql.SQL("GRANT INSERT ON audit TO {}").format(ident))
        with ThreadPoolExecutor(max_workers=8) as executor:

            def race(i):
                _, bound, subject, _ = tasks[codes[i % 2]]
                return bound.decide("run", {}, subject)

            self.assertEqual(sum(executor.map(race, range(16))), 3)
        self.assertFalse(service.stop(worker))
        db.execute(
            "UPDATE roles SET permissions=array_remove(permissions,%s)",
            ("invoke:" + who.role,),
        )
        self.assertFalse(auth.decide("agent", {}, who))
        db.execute(
            "UPDATE roles SET permissions=array_append(permissions,%s) WHERE name=%s",
            ("invoke:" + who.role, str(worker)),
        )
        self.assertTrue(auth.decide("agent", {}, who))
        for _ in range(8 - len(AGENTS[who.role]["tools"])):
            self.assertTrue(auth.decide("tool.request", {"tool": tool}, who))
        self.assertFalse(auth.decide("tool.request", {"tool": tool}, who))
        self.assertFalse(
            auth.allow(
                tok.model_copy(update={"jti": str(grant["agent_token"])}),
                "tool:" + tool,
                {},
            )
        )
        leaf = tasks[codes[-1]]
        self.assertTrue(leaf[1].decide("agent", {}, leaf[2]))
        service.stop(actor, role=codes[-1])
        self.assertFalse(leaf[1].decide("agent", {}, leaf[2]))
        service.stop(actor, role=codes[-1], resume=True)
        self.assertFalse(leaf[1].decide("agent", {}, leaf[2]))
        db.execute(
            "UPDATE execution_grants SET expires_at=now()-interval '1 second' WHERE task=%s",
            (tasks[codes[-2]][0],),
        )
        self.assertFalse(tasks[codes[-2]][1].decide("agent", {}, tasks[codes[-2]][2]))
        _, second, sub, _ = tasks[codes[1]]
        self.assertTrue(second.decide("agent", {}, sub))
        self.assertTrue(service.stop(actor, task=task))
        self.assertFalse(auth.allow(tok, "tool:" + tool, {}))
        self.assertTrue(service.stop(actor, task=task, resume=True))
        self.assertFalse(auth.decide("agent", {}, who))
        self.assertFalse(second.decide("agent", {}, sub))

        # New root tasks for revision, tenant and deployment stop tests.
        def root_job(key, admitted=True):
            job = insert(
                """tasks(tenant_id,rev,receiver,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status)
                VALUES(%s,%s,%s,%s,%s,'hash','endpoint','digest',now()+interval '2 minutes','working')""",
                rev,
                agents[codes[0]],
                worker,
                key,
            )
            insert(
                "sessions(tenant_id,task,agent,adk_session,expires_at) VALUES(%s,%s,%s,%s,now()+interval '2 minutes')",
                job,
                agents[codes[0]],
                key,
            )
            token = service.issue(actor, job, [], [], Limits(), shared)
            if not admitted:
                self.assertIsNone(token)
                return None
            bound = service.bind(job, token["id"])
            self.assertTrue(bound.decide("ready", [zone, codes[0]]))
            return bound

        old = root_job("old")
        superseded = rev
        rev = insert(
            "revisions(tenant_id,scope,version,snapshot_ref) VALUES(%s,%s,2,'snap2')",
            work,
        )
        # Started work keeps its pinned revision. New work must use the latest.
        self.assertTrue(old.decide("ready", [zone, codes[0]]))
        latest, rev = rev, superseded
        root_job("late", admitted=False)
        rev = latest
        third = root_job("third")
        db.execute("UPDATE deployment_switch SET paused=true")
        db.execute("UPDATE deployment_switch SET paused=false")
        self.assertFalse(old.decide("ready", [zone, codes[0]]))
        self.assertFalse(third.decide("ready", [zone, codes[0]]))
        fourth = root_job("fourth")
        self.assertTrue(service.stop(actor))
        self.assertFalse(fourth.decide("ready", [zone, codes[0]]))
        self.assertGreater(
            db.execute(
                "SELECT count(*) FROM audit WHERE details_ref='budget'"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            db.execute("SELECT count(*) FROM deployment_history").fetchone()[0], 2
        )

    def test_operations(self):
        self.exercise("operations")

    def test_lab(self):
        self.exercise("lab")
