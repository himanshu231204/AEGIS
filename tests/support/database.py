"""Integration test: requires a disposable local PostgreSQL cluster with CREATEDB and CREATEROLE."""

import os
import unittest
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

from mutex_ai.contracts.models import AGENTS
from mutex_ai.policy import Policy

DSN = os.getenv("MUTEX_AI_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2] / "db"


@unittest.skipUnless(DSN, "set MUTEX_AI_TEST_ADMIN_DSN for disposable PostgreSQL tests")
class DatabaseCase(unittest.TestCase):
    def database(self, zone):
        name = "test_" + uuid4().hex
        ident = sql.Identifier(name)
        admin = psycopg.connect(DSN, autocommit=True)
        self.addCleanup(admin.close)
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOBYPASSRLS").format(ident))
        self.addCleanup(admin.execute, sql.SQL("DROP ROLE {}").format(ident))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(ident))
        self.addCleanup(admin.execute, sql.SQL("DROP DATABASE {}").format(ident))
        url = make_conninfo(DSN, dbname=name)
        db = psycopg.connect(url, autocommit=True)
        self.addCleanup(db.close)
        for file in (
            "001_common",
            "002_" + zone,
            "003_policy",
            "004_supervisor",
            "005_effects",
            *(["006_cases", "007_case_list"] if zone == "operations" else []),
        ):
            db.execute((ROOT / (file + ".sql")).read_text())
        db.execute("SET search_path=mutex_ai,pg_catalog")
        tid = uuid4()
        db.execute("SELECT set_config('mutex_ai.tenant_id',%s,false)", (str(tid),))
        db.execute("INSERT INTO tenants(id,name) VALUES(%s,'demo')", (tid,))
        db.execute((ROOT / f"seed_{zone}.sql").read_text())
        db.execute(sql.SQL("GRANT USAGE ON SCHEMA mutex_ai TO {}").format(ident))
        for grant in (
            "SELECT ON ALL TABLES IN SCHEMA mutex_ai",
            "INSERT ON audit,execution_grants,execution_budgets,policy_stops",
            "DELETE ON policy_stops",
            "UPDATE ON execution_grants,execution_budgets",
            "INSERT,UPDATE ON execution_queue,execution_effects",
            "INSERT ON effect_results,artifacts",
            "INSERT ON exports" if zone == "operations" else "INSERT ON traces",
            "UPDATE(tenant_id) ON scheduler_limits",
            "UPDATE(status) ON tasks",
            "UPDATE(state) ON work",
            "UPDATE(expires_at) ON sessions",
            "UPDATE(singleton) ON deployment_switch",
        ):
            db.execute(sql.SQL("GRANT " + grant + " TO {}").format(ident))
        pool = ConnectionPool(
            url,
            kwargs={"options": "-c role=" + name},
            min_size=1,
            max_size=8,
            open=True,
        )
        self.addCleanup(pool.close)
        service = Policy(pool, zone, tid)

        def insert(statement, *args):
            return db.execute(
                "INSERT INTO " + statement + " RETURNING id", (tid, *args)
            ).fetchone()[0]

        actor = insert("principals(tenant_id,subject,kind) VALUES(%s,'admin','human')")
        worker = insert(
            "principals(tenant_id,subject,kind) VALUES(%s,'worker','service')"
        )
        codes = [k for k, v in AGENTS.items() if v["zone"] == zone]
        for person, permissions in [
            (actor, ["policy.issue", "policy.stop", "policy.resume"]),
            (worker, ["invoke:" + k for k in codes]),
        ]:
            role = insert(
                "roles(tenant_id,name,permissions) VALUES(%s,%s,%s)",
                str(person),
                permissions,
            )
            insert(
                "memberships(tenant_id,principal,role) VALUES(%s,%s,%s)", person, role
            )
        work = insert(
            "work(tenant_id,reference,owner,state) VALUES(%s,'scope',%s,'open')", worker
        )
        rev = insert(
            "revisions(tenant_id,scope,version,snapshot_ref) VALUES(%s,%s,1,'snap')",
            work,
        )
        agents = dict(db.execute("SELECT code,id FROM agents").fetchall())
        return db, tid, service, insert, actor, worker, codes, rev, agents, work, ident
