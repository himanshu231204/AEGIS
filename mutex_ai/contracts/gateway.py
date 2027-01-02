"""Contract adapters. Only the trusted service layer supplies ports."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import uuid4

import jwt
from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from .models import AGENTS, IO, Positive, Record, Ref
from .tools import TOOLS, catalog


class Grant(Record):
    sub: Ref
    tenant: Ref
    zone: Literal["lab", "operations"]
    scopeRef: Ref
    revision: Positive
    jobId: Ref
    jti: Ref
    scope: str


class Ports(Protocol):
    # Resolve a live task, check mTLS peer and credential binding, body references,
    # quotas, replay and current policy. Audit decisions independently.
    def allow(self, grant: Grant, operation: str, data: dict) -> bool: ...
    async def execute(self, grant: Grant, operation: str, data: dict) -> dict: ...


class Problem(Record):
    code: str
    requestId: str
    retryable: bool


ERRORS = {
    400: "invalid_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    422: "invalid_arguments",
    429: "rate_limited",
    500: "internal",
    502: "invalid_result",
    503: "unavailable",
    504: "deadline",
}


class Failure(Exception):
    def __init__(self, status):
        self.status = status if status in ERRORS else 500


def problem(status):
    return Problem(
        code=ERRORS.get(status, "internal"),
        requestId=uuid4().hex,
        retryable=status in (429, 503),
    )


class Gateway:
    def __init__(self, zone, issuer, public_key, ports: Ports):
        if zone not in ("operations", "lab"):
            raise ValueError("zone")
        self.zone, self.issuer, self.key, self.ports = zone, issuer, public_key, ports

    def authenticate(self, token, service):
        try:
            claims = jwt.decode(
                token,
                self.key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience="mutex_ai:" + self.zone + ":" + service,
                options={
                    "require": ["exp", "iat", "nbf", "iss", "aud"],
                    "strict_aud": True,
                },
            )
            if (
                any(type(claims[k]) is not int for k in ("iat", "nbf", "exp"))
                or not 0 < claims["exp"] - claims["iat"] <= 300
            ):
                raise Failure(401)
            grant = Grant.model_validate({k: claims[k] for k in Grant.model_fields})
        except (
            jwt.PyJWTError,
            ValidationError,
            KeyError,
            TypeError,
            ValueError,
            OverflowError,
        ):
            raise Failure(401) from None
        if grant.zone != self.zone:
            raise Failure(403)
        return grant

    def check(self, g, op, data):
        if op not in g.scope.split():
            raise Failure(403)
        try:
            allowed = self.ports.allow(g, op, data)
        except Exception:  # noqa: BLE001 - sanitize adapter failures at the trust boundary
            raise Failure(503) from None
        if allowed is not True:
            raise Failure(403)

    def tools(self, token):
        g = self.authenticate(token, "mcp")
        if AGENTS.get(g.sub, {}).get("zone") != self.zone:
            raise Failure(403)
        self.check(g, "tools:list", {})
        return [t for t in catalog(g.sub) if "tool:" + t.name in g.scope.split()]

    async def call(self, token, name, args):
        # The transport maps Failure to HTTP or JSON-RPC. Only execution
        # failures become is_error tool results.
        g = self.authenticate(token, "mcp")
        a = AGENTS.get(g.sub)
        if not a or a["zone"] != self.zone or name not in a["tools"]:
            raise Failure(403)
        _, req, res, _ = TOOLS[name]
        try:
            data = req.model_validate(args).model_dump()
        except ValidationError:
            raise Failure(422) from None
        op = "tool:" + name
        await asyncio.to_thread(self.check, g, op, data)
        try:
            raw = await self.ports.execute(g, op, data)
            try:
                out = res.model_validate(raw).model_dump(mode="json")
            except ValidationError:
                raise Failure(502) from None
            if len(json.dumps(out).encode()) > 65536:
                raise Failure(502)
            await asyncio.to_thread(
                self.check, g, "tool:" + name, {"validatedOutput": out}
            )
            return CallToolResult(
                structured_content=out,
                content=[TextContent(type="text", text=json.dumps(out))],
            )
        except Exception as e:  # noqa: BLE001 - sanitize adapter failures at the trust boundary
            status = e.status if isinstance(e, Failure) else 500
            return CallToolResult(
                is_error=True,
                content=[
                    TextContent(type="text", text=problem(status).model_dump_json())
                ],
            )

    async def invoke(self, agent, token, body):
        g = self.authenticate(token, "agent")
        a = AGENTS[agent]
        root = {"C0": "case-service", "R0": "lab-broker"}
        if a["zone"] != self.zone or not (
            root.get(agent) == g.sub
            or agent in AGENTS.get(g.sub, {}).get("delegates", [])
        ):
            raise Failure(403)
        if (g.scopeRef, g.revision, g.jobId) != (
            body.scopeRef,
            body.revision,
            body.jobId,
        ):
            raise Failure(409)
        if datetime.fromisoformat(body.deadline) <= datetime.now(UTC):
            raise Failure(504)
        data = body.model_dump(by_alias=True)
        if len(json.dumps(data, ensure_ascii=False).encode()) > 65536:
            raise Failure(413)
        op = "invoke:" + agent
        await asyncio.to_thread(self.check, g, op, data)
        try:
            raw = await self.ports.execute(g, op, data)
        except Failure:
            raise
        except TimeoutError:
            raise Failure(504) from None
        except Exception:  # noqa: BLE001 - sanitize adapter failures at the trust boundary
            raise Failure(503) from None
        try:
            out = IO[agent][1].model_validate(raw)
        except ValidationError:
            raise Failure(502) from None
        if (out.scopeRef, out.revision, out.jobId) != (g.scopeRef, g.revision, g.jobId):
            raise Failure(502)
        result = out.model_dump(by_alias=True)
        if len(json.dumps(result, ensure_ascii=False).encode()) > 65536:
            raise Failure(502)
        if datetime.fromisoformat(body.deadline) <= datetime.now(UTC):
            raise Failure(504)
        await asyncio.to_thread(self.check, g, op, {"validatedOutput": result})
        return out


bearer = HTTPBearer(auto_error=False)
bearer_dependency = Depends(bearer)


def create_app(gateway: Gateway):
    app = FastAPI(
        title="mutex-ai private " + gateway.zone,
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    async def failure(request, exc):
        status = (
            exc.status
            if isinstance(exc, Failure)
            else 422
            if isinstance(exc, RequestValidationError)
            else getattr(exc, "status_code", 500)
        )
        return JSONResponse(
            problem(status).model_dump(),
            status_code=status,
            headers={"WWW-Authenticate": "Bearer"} if status == 401 else {},
        )

    from starlette.exceptions import HTTPException as StarletteError

    for cls in [Failure, RequestValidationError, StarletteError, Exception]:
        app.add_exception_handler(cls, failure)

    def mount(agent):
        req, res = IO[agent]

        async def handle(body: req, credentials=bearer_dependency):
            if not credentials:
                raise Failure(401)
            return await gateway.invoke(agent, credentials.credentials, body)

        app.post(
            "/internal/v1/agents/" + agent + "/invoke",
            operation_id="invoke_" + agent,
            response_model=res,
            responses={
                s: {"model": Problem, "description": v} for s, v in ERRORS.items()
            },
        )(handle)

    for agent, a in AGENTS.items():
        if a["zone"] == gateway.zone:
            mount(agent)
    return app
