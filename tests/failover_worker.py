"""Disposable cluster only. Simulate loss of the first host immediately after commit."""

import json
import os
import re
import socket
import sys

from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

from aegis_runtime.effects import TransactionalPorts
from aegis_runtime.policy import Policy, one
from aegis_runtime.supervisor import Supervisor
from contracts.gateway import Grant

ARGS = {"step": "one", "artifactRefs": []}


def identity(worker, lease):
    with worker.policy.tx() as c:
        row = one(
            c,
            """SELECT t.job_key,g.tool_token FROM tasks t JOIN execution_grants g
            ON (t.tenant_id,t.id)=(g.tenant_id,g.task) WHERE t.id=%s""",
            lease.task,
        )
    return Grant(
        sub="C0",
        tenant=str(worker.tid),
        zone="operations",
        scopeRef="scope",
        revision=1,
        jobId=row["job_key"],
        jti=str(row["tool_token"]),
        scope="tool:case.route",
    )


def crash():
    db, tenant, principal = json.load(sys.stdin)
    if not re.fullmatch(r"test_[a-f0-9]{32}", db):
        raise ValueError("disposable database required")
    dsn = make_conninfo(os.environ["AEGIS_TEST_ADMIN_DSN"], dbname=db)
    pool = ConnectionPool(dsn, kwargs={"options": "-c role=" + db})
    worker = Supervisor(Policy(pool, "operations", tenant), principal)
    lease = worker.claim(["C0"])
    if lease is None or lease.fence != 1:
        raise RuntimeError("missing first lease")
    port = TransactionalPorts(worker, lease, "checkpoint", None)
    port.commit(identity(worker, lease), "tool:case.route", ARGS)
    print(socket.gethostname(), flush=True)
    os._exit(42)


if __name__ == "__main__":
    crash()
