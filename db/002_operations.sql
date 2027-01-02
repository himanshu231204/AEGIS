BEGIN;
SET LOCAL search_path = mutex_ai, pg_catalog;
ALTER TABLE agents ADD CONSTRAINT deployment_zone CHECK (code IN ('C0', 'B0', 'B1', 'B2', 'B3', 'B4', 'B5', 'P0', 'P1', 'P2', 'P3', 'P4', 'P5'));

-- Inventory and evidence
CREATE TABLE assets (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    external_key text NOT NULL,
    owner uuid NOT NULL,
    criticality text NOT NULL,
    UNIQUE (tenant_id, external_key),
    FOREIGN KEY (tenant_id, owner) REFERENCES principals(tenant_id, id)
);
CREATE INDEX ON assets (tenant_id, owner);

CREATE TABLE sources (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    provider text NOT NULL,
    external_key text NOT NULL,
    cursor_value text,
    UNIQUE (tenant_id, provider, external_key)
);

CREATE TABLE coverage (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    asset uuid NOT NULL,
    source uuid NOT NULL,
    expected_interval interval check(expected_interval>interval '0') NOT NULL,
    heartbeat timestamptz,
    last_error text,
    UNIQUE (tenant_id, asset, source),
    FOREIGN KEY (tenant_id, asset) REFERENCES assets(tenant_id, id),
    FOREIGN KEY (tenant_id, source) REFERENCES sources(tenant_id, id)
);
CREATE INDEX ON coverage (tenant_id, source);

CREATE TABLE events (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    source uuid NOT NULL,
    asset uuid NOT NULL,
    external_key text NOT NULL,
    observed_at timestamptz NOT NULL,
    kind text NOT NULL,
    UNIQUE (tenant_id, source, external_key),
    FOREIGN KEY (tenant_id, source) REFERENCES sources(tenant_id, id),
    FOREIGN KEY (tenant_id, asset) REFERENCES assets(tenant_id, id),
    FOREIGN KEY (tenant_id, asset,source) REFERENCES coverage(tenant_id, asset,source)
);
CREATE INDEX ON events (tenant_id, asset);

CREATE TABLE evidence (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    event uuid NOT NULL,
    object_ref text NOT NULL,
    digest text NOT NULL,
    retain_until timestamptz NOT NULL,
    legal_hold boolean default false NOT NULL,
    FOREIGN KEY (tenant_id, event) REFERENCES events(tenant_id, id)
);
CREATE INDEX ON evidence (tenant_id, event);

CREATE TABLE findings (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    source uuid NOT NULL,
    asset uuid NOT NULL,
    external_key text NOT NULL,
    build_ref text NOT NULL,
    severity text NOT NULL,
    state text NOT NULL,
    observed_at timestamptz NOT NULL,
    UNIQUE (tenant_id, source, asset, external_key, build_ref),
    FOREIGN KEY (tenant_id, source) REFERENCES sources(tenant_id, id),
    FOREIGN KEY (tenant_id, asset) REFERENCES assets(tenant_id, id),
    FOREIGN KEY (tenant_id, asset,source) REFERENCES coverage(tenant_id, asset,source)
);
CREATE INDEX ON findings (tenant_id, asset);


-- Investigations
CREATE TABLE cases (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    scope uuid NOT NULL,
    category text NOT NULL,
    priority text NOT NULL,
    UNIQUE (tenant_id, scope),
    FOREIGN KEY (tenant_id, scope) REFERENCES work(tenant_id, id)
);

CREATE TABLE case_findings (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    scope uuid NOT NULL,
    finding uuid NOT NULL,
    UNIQUE (tenant_id, scope, finding),
    FOREIGN KEY (tenant_id, scope) REFERENCES cases(tenant_id, scope),
    FOREIGN KEY (tenant_id, finding) REFERENCES findings(tenant_id, id)
);
CREATE INDEX ON case_findings (tenant_id, finding);

CREATE TABLE case_evidence (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    rev uuid NOT NULL,
    evidence_id uuid NOT NULL,
    UNIQUE (tenant_id, rev, evidence_id),
    FOREIGN KEY (tenant_id, rev) REFERENCES revisions(tenant_id, id),
    FOREIGN KEY (tenant_id, evidence_id) REFERENCES evidence(tenant_id, id)
);
CREATE INDEX ON case_evidence (tenant_id, evidence_id);

CREATE TABLE assessments (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    task uuid NOT NULL,
    artifact uuid NOT NULL,
    disposition text NOT NULL,
    UNIQUE (tenant_id, artifact),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id),
    FOREIGN KEY (tenant_id, artifact) REFERENCES artifacts(tenant_id, id),
    FOREIGN KEY (tenant_id, artifact,task) REFERENCES artifacts(tenant_id, id,task)
);
CREATE INDEX ON assessments (tenant_id, task);


-- Change control
CREATE TABLE policies (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    name text NOT NULL,
    version int NOT NULL,
    document_ref text NOT NULL,
    UNIQUE (tenant_id, name, version)
);

CREATE TABLE proposals (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    rev uuid NOT NULL,
    asset uuid NOT NULL,
    policy uuid NOT NULL,
    requester uuid NOT NULL,
    task uuid NOT NULL,
    playbook text NOT NULL,
    parameters_ref text NOT NULL,
    digest text NOT NULL,
    recovery_ref text NOT NULL,
    expires_at timestamptz NOT NULL,
    UNIQUE (tenant_id, id, requester),
    FOREIGN KEY (tenant_id, rev) REFERENCES revisions(tenant_id, id),
    FOREIGN KEY (tenant_id, asset) REFERENCES assets(tenant_id, id),
    FOREIGN KEY (tenant_id, policy) REFERENCES policies(tenant_id, id),
    FOREIGN KEY (tenant_id, requester) REFERENCES principals(tenant_id, id),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id),
    FOREIGN KEY (tenant_id, task,rev) REFERENCES tasks(tenant_id, id,rev)
);
CREATE INDEX ON proposals (tenant_id, rev);
CREATE INDEX ON proposals (tenant_id, asset);
CREATE INDEX ON proposals (tenant_id, policy);
CREATE INDEX ON proposals (tenant_id, requester);
CREATE INDEX ON proposals (tenant_id, task);

CREATE TABLE approvals (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    proposal uuid NOT NULL,
    requester uuid NOT NULL,
    reviewer uuid NOT NULL,
    decision text check(decision in ('approve','deny')) NOT NULL,
    valid_until timestamptz NOT NULL,
    check(requester<>reviewer),
    UNIQUE (tenant_id, id, proposal),
    FOREIGN KEY (tenant_id, proposal) REFERENCES proposals(tenant_id, id),
    FOREIGN KEY (tenant_id, requester) REFERENCES principals(tenant_id, id),
    FOREIGN KEY (tenant_id, reviewer) REFERENCES principals(tenant_id, id),
    FOREIGN KEY (tenant_id, proposal,requester) REFERENCES proposals(tenant_id, id,requester)
);
CREATE INDEX ON approvals (tenant_id, proposal);
CREATE INDEX ON approvals (tenant_id, requester);
CREATE INDEX ON approvals (tenant_id, reviewer);

CREATE TABLE authorizations (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    proposal uuid NOT NULL,
    approval uuid,
    mode text check(mode in ('preauthorized','reviewed')) NOT NULL,
    expires_at timestamptz NOT NULL,
    check((mode='reviewed')=(approval is not null)),
    UNIQUE (tenant_id, proposal),
    FOREIGN KEY (tenant_id, proposal) REFERENCES proposals(tenant_id, id),
    FOREIGN KEY (tenant_id, approval) REFERENCES approvals(tenant_id, id),
    FOREIGN KEY (tenant_id, approval,proposal) REFERENCES approvals(tenant_id, id,proposal)
);
CREATE INDEX ON authorizations (tenant_id, approval);

CREATE TABLE actions (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    authorization_id uuid NOT NULL,
    idempotency_key text NOT NULL,
    status text NOT NULL,
    receipt_ref text,
    previous_state_ref text NOT NULL,
    finished_at timestamptz,
    rollback_of uuid,
    UNIQUE (tenant_id, authorization_id),
    UNIQUE (tenant_id, idempotency_key),
    check(rollback_of<>id),
    FOREIGN KEY (tenant_id, authorization_id) REFERENCES authorizations(tenant_id, id),
    FOREIGN KEY (tenant_id, rollback_of) REFERENCES actions(tenant_id, id)
);
CREATE INDEX ON actions (tenant_id, rollback_of);

CREATE TABLE verifications (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    action uuid NOT NULL,
    task uuid NOT NULL,
    outcome text check(outcome in ('pending','verified','failed')) NOT NULL,
    health_ref text NOT NULL,
    observed_at timestamptz NOT NULL,
    UNIQUE (tenant_id, task),
    FOREIGN KEY (tenant_id, action) REFERENCES actions(tenant_id, id),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id)
);
CREATE INDEX ON verifications (tenant_id, action);

CREATE TABLE verification_evidence (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    verification uuid NOT NULL,
    evidence_id uuid NOT NULL,
    UNIQUE (tenant_id, verification, evidence_id),
    FOREIGN KEY (tenant_id, verification) REFERENCES verifications(tenant_id, id),
    FOREIGN KEY (tenant_id, evidence_id) REFERENCES evidence(tenant_id, id)
);
CREATE INDEX ON verification_evidence (tenant_id, evidence_id);


-- Transfer
CREATE TABLE exports (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    rev uuid NOT NULL,
    opaque_token uuid NOT NULL,
    draft_ref text NOT NULL,
    released_by uuid,
    released_at timestamptz,
    UNIQUE (tenant_id, opaque_token),
    check((released_by is null)=(released_at is null)),
    FOREIGN KEY (tenant_id, rev) REFERENCES revisions(tenant_id, id),
    FOREIGN KEY (tenant_id, released_by) REFERENCES principals(tenant_id, id)
);
CREATE INDEX ON exports (tenant_id, rev);
CREATE INDEX ON exports (tenant_id, released_by);

CREATE TABLE verdict_imports (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    export_id uuid NOT NULL,
    metrics_ref text NOT NULL,
    UNIQUE (tenant_id, export_id),
    FOREIGN KEY (tenant_id, export_id) REFERENCES exports(tenant_id, id)
);

CREATE INDEX ON events(tenant_id,asset,observed_at DESC);
CREATE INDEX ON findings(tenant_id,state,severity);
CREATE INDEX ON evidence(tenant_id,retain_until) WHERE NOT legal_hold;
CREATE TRIGGER protect_proposals BEFORE UPDATE ON proposals FOR EACH ROW EXECUTE FUNCTION immutable_row();
CREATE TRIGGER protect_approvals BEFORE UPDATE ON approvals FOR EACH ROW EXECUTE FUNCTION immutable_row();
CREATE TRIGGER protect_authorizations BEFORE UPDATE ON authorizations FOR EACH ROW EXECUTE FUNCTION immutable_row();
CREATE FUNCTION check_authorization() RETURNS trigger LANGUAGE plpgsql SET search_path=mutex_ai,pg_catalog AS $$
BEGIN
  IF NEW.expires_at<=clock_timestamp() OR NOT EXISTS (
    SELECT FROM proposals p JOIN revisions r ON (p.tenant_id,p.rev)=(r.tenant_id,r.id)
    WHERE p.tenant_id=NEW.tenant_id AND p.id=NEW.proposal AND p.expires_at>=NEW.expires_at
      AND NOT EXISTS (SELECT FROM revisions n WHERE n.tenant_id=r.tenant_id AND n.scope=r.scope AND n.version>r.version)
  ) THEN RAISE EXCEPTION 'expired or obsolete proposal' USING ERRCODE='23514'; END IF;
  IF NEW.mode='reviewed' AND NOT EXISTS (
    SELECT FROM approvals WHERE tenant_id=NEW.tenant_id AND id=NEW.approval
      AND proposal=NEW.proposal AND decision='approve' AND valid_until>=NEW.expires_at
  ) THEN RAISE EXCEPTION 'approval invalid' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER authorize_guard BEFORE INSERT ON authorizations FOR EACH ROW EXECUTE FUNCTION check_authorization();

-- Deny access without a trusted transaction-local tenant context.
DO $$
DECLARE tab text;
BEGIN
  FOREACH tab IN ARRAY ARRAY[
    'assets',
    'sources',
    'coverage',
    'events',
    'evidence',
    'findings',
    'cases',
    'case_findings',
    'case_evidence',
    'assessments',
    'policies',
    'proposals',
    'approvals',
    'authorizations',
    'actions',
    'verifications',
    'verification_evidence',
    'exports',
    'verdict_imports'
  ] LOOP
    EXECUTE format('ALTER TABLE mutex_ai.%I ENABLE ROW LEVEL SECURITY', tab);
    EXECUTE format('ALTER TABLE mutex_ai.%I FORCE ROW LEVEL SECURITY', tab);
    EXECUTE format($p$CREATE POLICY tenant_scope ON mutex_ai.%I USING (%I = nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid)$p$, tab, CASE WHEN tab='tenants' THEN 'id' ELSE 'tenant_id' END);
  END LOOP;
END $$;
COMMIT;
