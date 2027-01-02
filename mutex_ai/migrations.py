"""Forward-only SQL migrations for fresh, isolated zone databases."""

import hashlib
from uuid import UUID

import psycopg

from .config import Zone
from .paths import DATA

SQL = DATA / "db"


def plan(zone: Zone) -> list[tuple[str, str, str]]:
    if zone not in ("operations", "lab"):
        raise ValueError("unknown zone")
    names = ["001_common", f"002_{zone}", "003_policy", "004_supervisor", "005_effects"]
    if zone == "operations":
        names += ["006_cases", "007_case_list"]
    steps = []
    for name in names:
        text = (SQL / f"{name}.sql").read_text(encoding="utf8")
        lines = text.strip().splitlines()
        # Own the transaction so DDL and its checksum always commit together.
        while lines and (not lines[0].strip() or lines[0].startswith("--")):
            lines.pop(0)
        if not lines or lines[0] != "BEGIN;" or lines[-1] != "COMMIT;":
            raise ValueError(f"unexpected SQL wrapper in {name}")
        steps.append(
            (name, hashlib.sha256(text.encode()).hexdigest(), "\n".join(lines[1:-1]))
        )
    return steps


def migrate(
    db: psycopg.Connection[tuple[object, ...]], zone: Zone, *, check: bool = False
) -> list[str]:
    steps = plan(zone)
    with db.transaction():
        db.execute("SET LOCAL lock_timeout='5s'")
        db.execute("SELECT pg_advisory_xact_lock(167574829)")
        if not check:
            db.execute("CREATE SCHEMA IF NOT EXISTS mutex_ai_meta")
            db.execute("""CREATE TABLE IF NOT EXISTS mutex_ai_meta.history(
                name text PRIMARY KEY,digest text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())""")
        found = db.execute("SELECT to_regclass('mutex_ai_meta.history')").fetchone()
        history = (
            db.execute(
                "SELECT name,digest FROM mutex_ai_meta.history ORDER BY name"
            ).fetchall()
            if found and found[0]
            else []
        )
        if history != [(n, d) for n, d, _ in steps[: len(history)]]:
            raise ValueError("migration drift or wrong deployment zone")
        if (
            not history
            and db.execute(
                "SELECT 1 FROM pg_namespace WHERE nspname='mutex_ai'"
            ).fetchone()
        ):
            raise ValueError("existing unmanaged schema, review before adoption")
        pending = steps[len(history) :]
        if not check:
            for name, digest, statement in pending:
                db.execute(statement)
                db.execute(
                    "INSERT INTO mutex_ai_meta.history(name,digest) VALUES(%s,%s)",
                    (name, digest),
                )
        return [n for n, _, _ in pending]


def seed(db: psycopg.Connection[tuple[object, ...]], zone: Zone) -> UUID:
    """Create only the synthetic development tenant. Never overwrite existing tenants."""
    with db.transaction():
        if migrate(db, zone, check=True):
            raise ValueError("pending migrations")
        tenant = UUID(int=1 if zone == "operations" else 2)
        db.execute("SELECT set_config('mutex_ai.tenant_id',%s,true)", (str(tenant),))
        inserted = db.execute(
            "INSERT INTO mutex_ai.tenants(id,name) VALUES(%s,%s) ON CONFLICT(id) DO NOTHING RETURNING id",
            (tenant, "local-" + zone),
        ).fetchone()
        if inserted:
            db.execute((SQL / f"seed_{zone}.sql").read_text(encoding="utf8"))
            db.execute(
                "INSERT INTO mutex_ai.scheduler_limits(tenant_id) VALUES(%s)", (tenant,)
            )
        data = db.execute(
            "SELECT code FROM mutex_ai.agents WHERE tenant_id=%s", (tenant,)
        ).fetchall()
        if len(data) != (13 if zone == "operations" else 4):
            raise ValueError("invalid development seed")
        return tenant
