-- Apply after 003 in both databases, before deploying the new policy module.
BEGIN;
SET LOCAL search_path=mutex_ai,pg_catalog;
CREATE TABLE scheduler_limits (
    tenant_id uuid PRIMARY KEY REFERENCES tenants(id),
    tenant_slots int NOT NULL DEFAULT 16 CHECK (tenant_slots BETWEEN 1 AND 1024),
    worker_slots int NOT NULL DEFAULT 4 CHECK (worker_slots BETWEEN 1 AND 128),
    role_slots int NOT NULL DEFAULT 4 CHECK (role_slots BETWEEN 1 AND 128),
    sibling_slots int NOT NULL DEFAULT 4 CHECK (sibling_slots BETWEEN 1 AND 4),
    lease_seconds int NOT NULL DEFAULT 15 CHECK (lease_seconds BETWEEN 3 AND 120),
    max_attempts int NOT NULL DEFAULT 3 CHECK (max_attempts BETWEEN 1 AND 10)
);

CREATE TABLE execution_queue (
    tenant_id uuid NOT NULL,
    task uuid NOT NULL,
    priority int NOT NULL CHECK (priority BETWEEN 0 AND 9),
    enqueued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    state text NOT NULL DEFAULT 'pending'
        CHECK(state IN ('pending','leased','completed','failed','canceled')),
    worker uuid,
    fence bigint NOT NULL DEFAULT 0 CHECK (fence>=0),
    lease_key uuid,
    heartbeat_at timestamptz,
    lease_until timestamptz,
    result_ref text,
    PRIMARY KEY(tenant_id,task),
    FOREIGN KEY(tenant_id,task) REFERENCES tasks(tenant_id,id),
    FOREIGN KEY(tenant_id,worker) REFERENCES principals(tenant_id,id),
    FOREIGN KEY(tenant_id) REFERENCES scheduler_limits(tenant_id),
    CHECK ((state='leased')=(lease_key IS NOT NULL)),
    CHECK ((state='leased')=(lease_until IS NOT NULL)),
    CHECK (state<>'leased' OR (worker IS NOT NULL AND heartbeat_at IS NOT NULL)),
    CHECK ((state='completed')=(result_ref IS NOT NULL))
);
CREATE INDEX queue_pending ON execution_queue(tenant_id,priority DESC,enqueued_at,task)
    WHERE state='pending';
CREATE INDEX queue_recovery ON execution_queue(tenant_id,lease_until) WHERE state='leased';

-- Reserve before any non-idempotent callback. Unresolved receipts require review.
CREATE TABLE execution_effects (
    tenant_id uuid NOT NULL,
    task uuid NOT NULL,
    effect_key text NOT NULL,
    fence bigint NOT NULL,
    reserved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    receipt_ref text,
    PRIMARY KEY(tenant_id,task,effect_key),
    FOREIGN KEY(tenant_id,task) REFERENCES execution_queue(tenant_id,task)
);
DO $$
DECLARE tab text;
BEGIN
    FOREACH tab IN ARRAY ARRAY['scheduler_limits','execution_queue','execution_effects'] LOOP
        EXECUTE format('ALTER TABLE mutex_ai.%I ENABLE ROW LEVEL SECURITY',tab);
        EXECUTE format('ALTER TABLE mutex_ai.%I FORCE ROW LEVEL SECURITY',tab);
        EXECUTE format($p$CREATE POLICY tenant_scope ON mutex_ai.%I USING
          (tenant_id=nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid)$p$,tab);
    END LOOP;
END $$;
COMMIT;
