"""A2A 1.0 HTTP+JSON cancellation at a reviewed, role-specific endpoint."""

import asyncio
import random
import ssl
from dataclasses import dataclass

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .contracts.gateway import Failure, bearer_dependency
from .contracts.models import AGENTS
from .policy import one, task_row
from .supervisor import opaque


@dataclass(frozen=True)
class Endpoint:
    role: str
    key: str
    card_digest: str
    url: str

    def __post_init__(self):
        url = httpx.URL(self.url)
        if (
            self.role not in AGENTS
            or url.scheme != "https"
            or not url.host
            or url.userinfo
            or url.query
            or url.fragment
        ):
            raise ValueError("invalid directory entry")


STATES = {
    s: "TASK_STATE_" + s.upper().replace("-", "_")
    for s in (
        "working",
        "submitted",
        "input-required",
        "auth-required",
        "completed",
        "failed",
        "canceled",
        "rejected",
    )
}
STATES["queued"] = "TASK_STATE_SUBMITTED"


def task_status(supervisor, endpoint, remote_id, grant, cancel):
    tid = supervisor.tid
    with supervisor.policy.tx() as c:
        row = one(
            c,
            """SELECT t.id,t.context_id,g.agent_token FROM tasks t
            JOIN execution_grants g ON (g.tenant_id,g.task)=(t.tenant_id,t.id)
            WHERE t.tenant_id=%s AND t.endpoint_key=%s AND t.remote_id=%s AND t.card_digest=%s
            FOR UPDATE OF t""",
            tid,
            endpoint.key,
            remote_id,
            endpoint.card_digest,
        )
        if not row or not row["context_id"]:
            raise Failure(404)
        t = task_row(c, tid, row["id"])
        if not t or t["code"] != endpoint.role:
            raise Failure(404)
        sender = t["caller"] or {"C0": "case-service", "R0": "lab-broker"}.get(
            endpoint.role
        )
        if t["caller"] and endpoint.role not in AGENTS[t["caller"]]["delegates"]:
            raise Failure(404)
        if (
            grant.sub,
            grant.tenant,
            grant.scopeRef,
            grant.revision,
            grant.jobId,
            grant.jti,
        ) != (
            sender,
            str(tid),
            t["reference"],
            t["version"],
            t["job_key"],
            str(row["agent_token"]),
        ):
            raise Failure(404)
        status = t["status"]
        if cancel:
            if status in ("completed", "failed", "canceled", "rejected"):
                raise Failure(400)
            supervisor._cancel_tree(c, row["id"])
            status = "canceled"
        return {
            "id": remote_id,
            "contextId": row["context_id"],
            "status": {"state": STATES[status]},
        }


def cancellation_app(supervisor, endpoint, gateway, verified_peer):
    """verified_peer resolves the authenticated mTLS identity outside request headers."""
    if (
        gateway.zone != supervisor.policy.zone
        or AGENTS[endpoint.role]["zone"] != gateway.zone
    ):
        raise ValueError("zone mismatch")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def error(code, reason):
        status = {
            400: "FAILED_PRECONDITION",
            401: "UNAUTHENTICATED",
            403: "PERMISSION_DENIED",
            404: "NOT_FOUND",
            503: "UNAVAILABLE",
        }[code]
        details = []
        if reason in ("TASK_NOT_FOUND", "TASK_NOT_CANCELABLE", "VERSION_NOT_SUPPORTED"):
            details = [
                {
                    "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                    "domain": "a2a-protocol.org",
                    "reason": reason,
                }
            ]
        return JSONResponse(
            {
                "error": {
                    "code": code,
                    "status": status,
                    "message": reason,
                    "details": details,
                }
            },
            status_code=code,
        )

    def handle(request: Request, remote_id: str, credentials=bearer_dependency):
        if request.headers.get("A2A-Version") != "1.0":
            return error(400, "VERSION_NOT_SUPPORTED")
        if not credentials:
            return error(401, "UNAUTHENTICATED")
        try:
            grant = gateway.authenticate(credentials.credentials, "cancel")
            if (
                grant.scope != "cancel:" + endpoint.role
                or verified_peer(request) != grant.sub
            ):
                raise Failure(403)
            return task_status(
                supervisor, endpoint, remote_id, grant, request.method == "POST"
            )
        except PermissionError:
            return error(403, "DENIED")
        except Failure as exc:
            return error(
                exc.status,
                {404: "TASK_NOT_FOUND", 400: "TASK_NOT_CANCELABLE"}.get(
                    exc.status, "DENIED"
                ),
            )
        except Exception:  # noqa: BLE001 - no internal details at the wire boundary
            return error(503, "UNAVAILABLE")

    app.post("/tasks/{remote_id}:cancel")(handle)
    app.get("/tasks/{remote_id}")(handle)
    return app


class CancelClient:
    def __init__(self, endpoint, *, ca, cert, key):
        self.endpoint = endpoint
        self.tls = ssl.create_default_context(cafile=ca)
        self.tls.load_cert_chain(cert, key)

    async def cancel(self, remote_id, context_id, token, *, timeout=5):
        async with (
            asyncio.timeout(timeout),
            httpx.AsyncClient(
                verify=self.tls, trust_env=False, follow_redirects=False, timeout=2
            ) as client,
        ):
            return await self._send(client, remote_id, context_id, token)

    async def _send(self, client, remote_id, context_id, token):
        path = self.endpoint.url.rstrip("/") + "/tasks/" + opaque(remote_id)
        headers = {"A2A-Version": "1.0", "Authorization": "Bearer " + token}
        for attempt in range(3):
            try:
                response = await client.post(path + ":cancel", headers=headers, json={})
                if response.status_code == 400:
                    response = await client.get(path, headers=headers)
                if response.status_code == 200:
                    task = response.json()
                    if (
                        task.get("id") != remote_id
                        or task.get("contextId") != context_id
                    ):
                        raise Failure(502)
                    state = task["status"]["state"]
                    if state not in STATES.values():
                        raise Failure(502)
                    if state in (
                        "TASK_STATE_COMPLETED",
                        "TASK_STATE_FAILED",
                        "TASK_STATE_REJECTED",
                        "TASK_STATE_CANCELED",
                    ):
                        return task
                elif response.status_code not in (429, 502, 503, 504):
                    raise Failure(
                        response.status_code
                        if response.status_code in (401, 403, 404)
                        else 502
                    )
            except httpx.TransportError:
                pass
            except (ValueError, TypeError, KeyError, AttributeError):
                raise Failure(502) from None
            if attempt < 2:
                await asyncio.sleep(random.uniform(0.03, 0.12) * (attempt + 1))
        raise Failure(503)
