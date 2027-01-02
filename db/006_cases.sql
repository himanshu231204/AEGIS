-- Operations only. Apply after 005, before starting the case service.
BEGIN;
SET LOCAL search_path=mutex_ai,pg_catalog;
-- Insert order for correlation. Connectors insert under the tenant lock that the
-- case service also holds, so a position never skips an uncommitted event.
ALTER TABLE events ADD COLUMN seq bigint GENERATED ALWAYS AS IDENTITY;
CREATE UNIQUE INDEX event_order ON events(tenant_id,seq);
CREATE INDEX event_kinds ON events(tenant_id,asset,kind,observed_at,seq);
CREATE TABLE case_scan (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    rule text NOT NULL,
    position bigint NOT NULL CHECK (position>=0),
    PRIMARY KEY (tenant_id,rule)
);

-- Trusted correlation state for cases opened by a rule. Agents never read this table.
CREATE TABLE case_control (
    tenant_id uuid NOT NULL,
    scope uuid NOT NULL,
    asset uuid NOT NULL,
    rule text NOT NULL,
    revision_limit int NOT NULL CHECK (revision_limit>0),
    -- Matching events not attached because a flood exceeded the size caps.
    skipped bigint NOT NULL DEFAULT 0 CHECK (skipped>=0),
    closed_at timestamptz,
    -- Events up to this position belong to the closed case, not to a new burst.
    closed_seq bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id,scope),
    FOREIGN KEY (tenant_id,scope) REFERENCES cases(tenant_id,scope),
    FOREIGN KEY (tenant_id,asset) REFERENCES assets(tenant_id,id)
);
-- The database, not only the service, allows one open case per asset and rule.
CREATE UNIQUE INDEX one_open_case ON case_control(tenant_id,asset,rule) WHERE closed_at IS NULL;

-- Evidence attached to a case. rev IS NULL means it waits for the next revision.
-- A row with rev set but no case_evidence link was left out by the revision size cap.
CREATE TABLE case_inbox (
    tenant_id uuid NOT NULL,
    scope uuid NOT NULL,
    evidence_id uuid NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    rev uuid,
    withdrawn_at timestamptz,
    PRIMARY KEY (tenant_id,scope,evidence_id),
    FOREIGN KEY (tenant_id,scope) REFERENCES case_control(tenant_id,scope),
    FOREIGN KEY (tenant_id,evidence_id) REFERENCES evidence(tenant_id,id),
    FOREIGN KEY (tenant_id,rev) REFERENCES revisions(tenant_id,id)
);
CREATE INDEX ON case_inbox(tenant_id,evidence_id);
CREATE INDEX case_waiting ON case_inbox(tenant_id,scope,received_at)
    WHERE rev IS NULL AND withdrawn_at IS NULL;

DO $$
DECLARE tab text;
BEGIN
    FOREACH tab IN ARRAY ARRAY['case_scan','case_control','case_inbox'] LOOP
        EXECUTE format('ALTER TABLE mutex_ai.%I ENABLE ROW LEVEL SECURITY',tab);
        EXECUTE format('ALTER TABLE mutex_ai.%I FORCE ROW LEVEL SECURITY',tab);
        EXECUTE format($p$CREATE POLICY tenant_scope ON mutex_ai.%I USING
          (tenant_id=nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid)$p$,tab);
    END LOOP;
END $$;
COMMIT;
