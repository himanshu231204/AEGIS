-- Apply once in each deployment after its 002 migration.
BEGIN;
SET LOCAL search_path = mutex_ai, pg_catalog;

CREATE TABLE policy_stops (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    target text NOT NULL,
    PRIMARY KEY (tenant_id, target)
);

CREATE TABLE execution_budgets (
    tenant_id uuid NOT NULL,
    rev uuid NOT NULL,
    remaining jsonb NOT NULL CHECK (jsonb_typeof(remaining)='object'),
    PRIMARY KEY (tenant_id,rev),
    FOREIGN KEY (tenant_id,rev) REFERENCES revisions(tenant_id,id)
);

CREATE TABLE execution_grants (
    tenant_id uuid NOT NULL,
    task uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    agent_token uuid NOT NULL DEFAULT gen_random_uuid(),
    tool_token uuid NOT NULL DEFAULT gen_random_uuid(),
    issuer uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    tools text[] NOT NULL,
    resources text[] NOT NULL,
    remaining jsonb NOT NULL CHECK (jsonb_typeof(remaining)='object'),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,task),
    UNIQUE (tenant_id,agent_token),
    UNIQUE (tenant_id,tool_token),
    FOREIGN KEY (tenant_id,task) REFERENCES tasks(tenant_id,id),
    FOREIGN KEY (tenant_id,issuer) REFERENCES principals(tenant_id,id)
);

-- No tenant token can toggle the deployment switch. UPDATE is reserved for DB operators.
CREATE TABLE deployment_switch (
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
    paused boolean NOT NULL DEFAULT false,
    epoch bigint NOT NULL DEFAULT 1
);
INSERT INTO deployment_switch DEFAULT VALUES;
ALTER TABLE execution_grants ADD COLUMN epoch bigint NOT NULL;
CREATE TABLE deployment_history (
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    operator_name text NOT NULL,
    paused boolean NOT NULL,
    epoch bigint NOT NULL
);
CREATE FUNCTION record_switch() RETURNS trigger LANGUAGE plpgsql
SET search_path=mutex_ai,pg_catalog AS $$
BEGIN
    NEW.epoch := OLD.epoch + 1;
    INSERT INTO deployment_history(operator_name,paused,epoch)
    VALUES (session_user,NEW.paused,NEW.epoch);
    RETURN NEW;
END $$;
CREATE TRIGGER record_switch BEFORE UPDATE ON deployment_switch
    FOR EACH ROW EXECUTE FUNCTION record_switch();
CREATE TRIGGER protect_switch_history BEFORE UPDATE OR DELETE ON deployment_history
    FOR EACH ROW EXECUTE FUNCTION immutable_row();

DO $$
DECLARE tab text;
BEGIN
    FOREACH tab IN ARRAY ARRAY['execution_grants','execution_budgets','policy_stops'] LOOP
        EXECUTE format('ALTER TABLE mutex_ai.%I ENABLE ROW LEVEL SECURITY', tab);
        EXECUTE format('ALTER TABLE mutex_ai.%I FORCE ROW LEVEL SECURITY', tab);
        EXECUTE format($p$CREATE POLICY tenant_scope ON mutex_ai.%I USING
          (tenant_id=nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid)$p$, tab);
    END LOOP;
END $$;
CREATE INDEX ON audit(tenant_id,task,created_at);
COMMIT;
