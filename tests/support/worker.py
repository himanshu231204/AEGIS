from uuid import uuid4

from mutex_ai.contracts.models import AGENTS
from mutex_ai.policy import Limits
from mutex_ai.supervisor import Supervisor
from tests.support.database import DatabaseCase


class WorkerCase(DatabaseCase):
    def setup_zone(self, zone="operations"):
        (
            self.db,
            self.tid,
            self.policy,
            self.insert,
            admin,
            self.worker,
            self.roles,
            self.rev,
            self.agents,
            *_,
        ) = self.database(zone)
        self.admin = admin
        self.ops = Supervisor(self.policy, admin)
        self.bot = Supervisor(self.policy, self.worker)
        self.db.execute(
            "INSERT INTO scheduler_limits(tenant_id,lease_seconds) VALUES(%s,3)",
            (self.tid,),
        )
        self.db.execute(
            "UPDATE roles SET permissions=permissions||%s WHERE name=%s",
            (["scheduler.submit", "scheduler.recover", "scheduler.cancel"], str(admin)),
        )
        self.db.execute(
            "UPDATE roles SET permissions=permissions||%s WHERE name=%s",
            (["worker:" + k for k in self.roles], str(self.worker)),
        )

    def job(self, role="C0", parent=None, priority=0, resources=(), shared=None):
        caller = next((k for k in self.roles if role in AGENTS[k]["delegates"]), None)
        key = uuid4().hex
        task = self.insert(
            """tasks(tenant_id,rev,receiver,caller,parent,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status)
           VALUES(%s,%s,%s,%s,%s,%s,%s,'digest','endpoint','card',now()+interval '2 minutes','submitted')""",
            self.rev,
            self.agents[role],
            self.agents.get(caller),
            parent,
            self.worker,
            key,
        )
        self.insert(
            "sessions(tenant_id,task,agent,adk_session,expires_at) VALUES(%s,%s,%s,%s,now()+interval '2 minutes')",
            task,
            self.agents[role],
            key,
        )
        grant = self.policy.issue(
            self.admin,
            task,
            AGENTS[role]["tools"],
            resources,
            Limits(),
            shared or Limits(),
        )
        self.assertTrue(grant)
        self.assertTrue(self.ops.enqueue(task, priority))
        self.assertFalse(self.ops.enqueue(task, priority))
        return task

    def expire(self, task):
        self.db.execute(
            "UPDATE execution_queue SET lease_until=now()-interval '1 second' WHERE task=%s",
            (task,),
        )

    def state(self, task):
        return self.db.execute(
            "SELECT state FROM execution_queue WHERE task=%s", (task,)
        ).fetchone()[0]
