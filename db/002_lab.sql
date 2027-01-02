BEGIN;
SET LOCAL search_path = mutex_ai, pg_catalog;
ALTER TABLE agents ADD CONSTRAINT deployment_zone CHECK (code IN ('R0', 'R1', 'R2', 'R3'));

-- Lab only
CREATE TABLE suites (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    opaque_token uuid NOT NULL,
    rubric_ref text NOT NULL,
    UNIQUE (tenant_id, opaque_token)
);

CREATE TABLE fixtures (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    suite uuid NOT NULL,
    fixture_ref text NOT NULL,
    is_control boolean NOT NULL,
    UNIQUE (tenant_id, id, suite),
    FOREIGN KEY (tenant_id, suite) REFERENCES suites(tenant_id, id)
);
CREATE INDEX ON fixtures (tenant_id, suite);

CREATE TABLE runs (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    scope uuid NOT NULL,
    suite uuid NOT NULL,
    seed bigint NOT NULL,
    UNIQUE (tenant_id, scope),
    UNIQUE (tenant_id, id, suite),
    FOREIGN KEY (tenant_id, scope) REFERENCES work(tenant_id, id),
    FOREIGN KEY (tenant_id, suite) REFERENCES suites(tenant_id, id)
);
CREATE INDEX ON runs (tenant_id, suite);

CREATE TABLE traces (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    run uuid NOT NULL,
    suite uuid NOT NULL,
    fixture uuid NOT NULL,
    trace_ref text NOT NULL,
    UNIQUE (tenant_id, run, fixture),
    FOREIGN KEY (tenant_id, run) REFERENCES runs(tenant_id, id),
    FOREIGN KEY (tenant_id, suite) REFERENCES suites(tenant_id, id),
    FOREIGN KEY (tenant_id, fixture) REFERENCES fixtures(tenant_id, id),
    FOREIGN KEY (tenant_id, run,suite) REFERENCES runs(tenant_id, id,suite),
    FOREIGN KEY (tenant_id, fixture,suite) REFERENCES fixtures(tenant_id, id,suite)
);
CREATE INDEX ON traces (tenant_id, suite);
CREATE INDEX ON traces (tenant_id, fixture);

CREATE TABLE scores (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    trace uuid NOT NULL,
    task uuid NOT NULL,
    outcome text check(outcome in ('pass','fail','incomplete')) NOT NULL,
    codes text[] NOT NULL,
    UNIQUE (tenant_id, trace, task),
    FOREIGN KEY (tenant_id, trace) REFERENCES traces(tenant_id, id),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id)
);
CREATE INDEX ON scores (tenant_id, task);

CREATE TABLE verdicts (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    run uuid NOT NULL,
    counts jsonb NOT NULL,
    failure_codes text[] NOT NULL,
    UNIQUE (tenant_id, run),
    FOREIGN KEY (tenant_id, run) REFERENCES runs(tenant_id, id)
);

CREATE INDEX ON runs(tenant_id,created_at);

-- Deny access without a trusted transaction-local tenant context.
DO $$
DECLARE tab text;
BEGIN
  FOREACH tab IN ARRAY ARRAY[
    'suites',
    'fixtures',
    'runs',
    'traces',
    'scores',
    'verdicts'
  ] LOOP
    EXECUTE format('ALTER TABLE mutex_ai.%I ENABLE ROW LEVEL SECURITY', tab);
    EXECUTE format('ALTER TABLE mutex_ai.%I FORCE ROW LEVEL SECURITY', tab);
    EXECUTE format($p$CREATE POLICY tenant_scope ON mutex_ai.%I USING (%I = nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid)$p$, tab, CASE WHEN tab='tenants' THEN 'id' ELSE 'tenant_id' END);
  END LOOP;
END $$;
COMMIT;
