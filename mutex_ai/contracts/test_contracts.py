import asyncio
import time
import unittest

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from .gateway import Failure, Gateway, create_app
from .models import AGENTS, IO
from .tools import TOOLS


def sample(model):
    schema = model.model_json_schema()

    def val(s):
        if "$ref" in s:
            return val(schema["$defs"][s["$ref"].split("/")[-1]])
        if "const" in s:
            return s["const"]
        if "enum" in s:
            return s["enum"][0]
        if "anyOf" in s:
            return None
        if s["type"] == "object":
            return {k: val(v) for k, v in s["properties"].items()}
        if s["type"] == "array":
            return [val(s["items"])] * s.get("minItems", 0)
        if s["type"] == "boolean":
            return False
        if s["type"] == "integer":
            return 1
        if "T" in s.get("pattern", "") and "Z$" in s["pattern"]:
            return "2099-01-01T00:00:00Z"
        return "ref"

    result = val(schema)
    if result.get("kind") == "slice":
        result["payload"]["window"] = ["2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"]
    return result


class Fake:
    allowed = True
    invalid = False

    def allow(self, g, op, data):
        return self.allowed

    async def execute(self, g, op, data):
        if self.invalid:
            return {"private": "must not leak"}
        kind, name = op.split(":")
        return sample(IO[name][1] if kind == "invoke" else TOOLS[name][2])


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.fake = Fake()
        self.gates = {
            z: Gateway(z, "test", self.key.public_key(), self.fake)
            for z in ["operations", "lab"]
        }
        self.clients = {z: TestClient(create_app(g)) for z, g in self.gates.items()}

    def token(self, sub, zone, service, scope, **overrides):
        now = int(time.time())
        claims = {
            "sub": sub,
            "iss": "test",
            "aud": f"mutex_ai:{zone}:{service}",
            "tenant": "org",
            "zone": zone,
            "scope": scope,
            "iat": now,
            "exp": now + 120,
            "nbf": now,
            "jti": "nonce",
            "jobId": "ref",
            "scopeRef": "ref",
            "revision": 1,
        }
        return jwt.encode(claims | overrides, self.key, algorithm="RS256")

    def post(self, agent, caller, body=None, **kw):
        z = AGENTS[agent]["zone"]
        t = self.token(caller, z, "agent", "invoke:" + agent, **kw)
        return self.clients[z].post(
            "/internal/v1/agents/" + agent + "/invoke",
            json=body or sample(IO[agent][0]),
            headers={"Authorization": "Bearer " + t},
        )

    def test_routes(self):
        for k in AGENTS:
            src = next(
                (a for a, v in AGENTS.items() if k in v["delegates"]),
                {"C0": "case-service", "R0": "lab-broker"}.get(k),
            )
            r = self.post(k, src)
            self.assertEqual(r.status_code, 200, (k, r.text))
            IO[k][1].model_validate(r.json())
            self.assertEqual(self.post(k, k).status_code, 403)

    def test_tools(self):
        self.assertEqual(set(TOOLS), {n for a in AGENTS.values() for n in a["tools"]})
        for k, a in AGENTS.items():
            z = a["zone"]
            gw = self.gates[z]
            t = self.token(
                k, z, "mcp", "tools:list " + " ".join("tool:" + n for n in TOOLS)
            )
            self.assertEqual([x.name for x in gw.tools(t)], a["tools"])
            for name, (_, req, res, _) in TOOLS.items():
                if name in a["tools"]:
                    result = asyncio.run(gw.call(t, name, sample(req)))
                    self.assertFalse(result.is_error, name)
                    res.model_validate(result.structured_content)
                else:
                    with self.assertRaises(Failure) as error:
                        asyncio.run(gw.call(t, name, {}))
                    self.assertEqual(error.exception.status, 403)

    def test_denials(self):
        self.assertEqual(self.post("B1", "B0", aud="wrong").status_code, 401)
        self.assertEqual(self.post("B1", "B0", exp=1).status_code, 401)
        self.assertEqual(self.post("B1", "B0", revision=2).status_code, 409)
        self.assertEqual(
            self.post("B1", "B0", sample(IO["B1"][0]) | {"tenant": "x"}).status_code,
            422,
        )
        self.assertEqual(self.post("B1", "R0").status_code, 403)
        self.fake.allowed = False
        self.assertEqual(self.post("B1", "B0").status_code, 403)
        self.fake.allowed = True
        self.fake.invalid = True
        r = self.post("B1", "B0")
        self.assertEqual(r.status_code, 502)
        self.assertNotIn("private", r.text)
        gw = self.gates["operations"]
        t = self.token("C0", "operations", "mcp", "tool:case.snapshot")
        with self.assertRaises(Failure):
            asyncio.run(gw.call(t, "case.snapshot", {"tenant": "x"}))
        self.assertTrue(asyncio.run(gw.call(t, "case.snapshot", {})).is_error)

    def test_profile(self):
        for z, g in self.gates.items():
            spec = create_app(g).openapi()
            self.assertEqual(
                set(spec["paths"]),
                {
                    "/internal/v1/agents/" + k + "/invoke"
                    for k, a in AGENTS.items()
                    if a["zone"] == z
                },
            )
            for op in spec["paths"].values():
                self.assertTrue(op["post"]["security"])
