BEGIN;
CREATE SCHEMA mutex_ai;
REVOKE ALL ON SCHEMA mutex_ai FROM PUBLIC;
SET LOCAL search_path = mutex_ai, pg_catalog;

-- Identity and access
CREATE TABLE tenants (
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (id),
    name text unique NOT NULL
);

CREATE TABLE principals (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    subject text NOT NULL,
    kind text check(kind in ('human','service')) NOT NULL,
    UNIQUE (tenant_id, subject)
);

CREATE TABLE roles (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    name text NOT NULL,
    permissions text[] NOT NULL,
    UNIQUE (tenant_id, name)
);

CREATE TABLE memberships (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    principal uuid NOT NULL,
    role uuid NOT NULL,
    UNIQUE (tenant_id, principal, role),
    FOREIGN KEY (tenant_id, principal) REFERENCES principals(tenant_id, id),
    FOREIGN KEY (tenant_id, role) REFERENCES roles(tenant_id, id)
);
CREATE INDEX ON memberships (tenant_id, role);


-- Registry and work
CREATE TABLE agents (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    code text NOT NULL,
    skill text NOT NULL,
    name text NOT NULL,
    kind text NOT NULL,
    input_kind text NOT NULL,
    output_kind text NOT NULL,
    session_keys text[] NOT NULL,
    UNIQUE (tenant_id, code),
    UNIQUE (tenant_id, skill)
);

CREATE TABLE tool_grants (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    agent uuid NOT NULL,
    tool text NOT NULL,
    UNIQUE (tenant_id, agent, tool),
    FOREIGN KEY (tenant_id, agent) REFERENCES agents(tenant_id, id)
);

CREATE TABLE routes (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    caller uuid NOT NULL,
    receiver uuid NOT NULL,
    UNIQUE (tenant_id, caller, receiver),
    check(caller<>receiver),
    FOREIGN KEY (tenant_id, caller) REFERENCES agents(tenant_id, id),
    FOREIGN KEY (tenant_id, receiver) REFERENCES agents(tenant_id, id)
);
CREATE INDEX ON routes (tenant_id, receiver);

CREATE TABLE work (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    reference text NOT NULL,
    owner uuid NOT NULL,
    state text NOT NULL,
    UNIQUE (tenant_id, reference),
    FOREIGN KEY (tenant_id, owner) REFERENCES principals(tenant_id, id)
);
CREATE INDEX ON work (tenant_id, owner);

CREATE TABLE revisions (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    scope uuid NOT NULL,
    version int check(version>0) NOT NULL,
    snapshot_ref text NOT NULL,
    UNIQUE (tenant_id, scope, version),
    FOREIGN KEY (tenant_id, scope) REFERENCES work(tenant_id, id)
);


-- Delegation
CREATE TABLE tasks (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    rev uuid NOT NULL,
    receiver uuid NOT NULL,
    caller uuid,
    parent uuid,
    initiator uuid NOT NULL,
    job_key text NOT NULL,
    request_digest text NOT NULL,
    remote_id text,
    context_id text,
    endpoint_key text NOT NULL,
    card_digest text NOT NULL,
    deadline timestamptz NOT NULL,
    status text check(status in ('queued','submitted','working','input-required','auth-required','completed','failed','rejected','canceled')) NOT NULL,
    UNIQUE (tenant_id, rev, receiver, initiator, job_key),
    UNIQUE (tenant_id, endpoint_key, remote_id),
    UNIQUE (tenant_id, id, rev, receiver),
    UNIQUE (tenant_id, id, receiver),
    UNIQUE (tenant_id, id, rev),
    check((parent is null)=(caller is null)),
    check(parent<>id),
    FOREIGN KEY (tenant_id, rev) REFERENCES revisions(tenant_id, id),
    FOREIGN KEY (tenant_id, receiver) REFERENCES agents(tenant_id, id),
    FOREIGN KEY (tenant_id, caller) REFERENCES agents(tenant_id, id),
    FOREIGN KEY (tenant_id, parent) REFERENCES tasks(tenant_id, id),
    FOREIGN KEY (tenant_id, initiator) REFERENCES principals(tenant_id, id),
    FOREIGN KEY (tenant_id, caller,receiver) REFERENCES routes(tenant_id, caller,receiver),
    FOREIGN KEY (tenant_id, parent,rev,caller) REFERENCES tasks(tenant_id, id,rev,receiver)
);
CREATE INDEX ON tasks (tenant_id, receiver);
CREATE INDEX ON tasks (tenant_id, caller);
CREATE INDEX ON tasks (tenant_id, parent);
CREATE INDEX ON tasks (tenant_id, initiator);

CREATE TABLE messages (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    task uuid NOT NULL,
    message_id text NOT NULL,
    direction text check(direction in ('in','out')) NOT NULL,
    kind text NOT NULL,
    schema_version text NOT NULL,
    body_ref text NOT NULL,
    UNIQUE (tenant_id, task, message_id),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id)
);

CREATE TABLE task_history (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    task uuid NOT NULL,
    seq bigint NOT NULL,
    status text NOT NULL,
    reason text,
    UNIQUE (tenant_id, task, seq),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id)
);

CREATE TABLE artifacts (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    task uuid NOT NULL,
    artifact_key text NOT NULL,
    kind text NOT NULL,
    object_ref text NOT NULL,
    digest text NOT NULL,
    UNIQUE (tenant_id, task, artifact_key),
    UNIQUE (tenant_id, id, task),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id)
);


-- Memory and execution
CREATE TABLE sessions (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    task uuid NOT NULL,
    agent uuid NOT NULL,
    adk_session text NOT NULL,
    expires_at timestamptz NOT NULL,
    UNIQUE (tenant_id, task),
    UNIQUE (tenant_id, agent, adk_session),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id),
    FOREIGN KEY (tenant_id, agent) REFERENCES agents(tenant_id, id),
    FOREIGN KEY (tenant_id, task,agent) REFERENCES tasks(tenant_id, id,receiver)
);

CREATE TABLE session_events (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    session uuid NOT NULL,
    seq bigint NOT NULL,
    invocation text NOT NULL,
    event_ref text NOT NULL,
    UNIQUE (tenant_id, session, seq),
    FOREIGN KEY (tenant_id, session) REFERENCES sessions(tenant_id, id)
);

CREATE TABLE memory (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    session uuid NOT NULL,
    key text NOT NULL,
    value_ref text NOT NULL,
    expires_at timestamptz NOT NULL,
    UNIQUE (tenant_id, session, key),
    FOREIGN KEY (tenant_id, session) REFERENCES sessions(tenant_id, id)
);

CREATE TABLE knowledge (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    name text NOT NULL,
    version int NOT NULL,
    object_ref text NOT NULL,
    published_by uuid NOT NULL,
    UNIQUE (tenant_id, name, version),
    FOREIGN KEY (tenant_id, published_by) REFERENCES principals(tenant_id, id)
);
CREATE INDEX ON knowledge (tenant_id, published_by);

CREATE TABLE tool_calls (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    task uuid NOT NULL,
    agent uuid NOT NULL,
    tool text NOT NULL,
    decision text check(decision in ('allow','deny')) NOT NULL,
    request_ref text NOT NULL,
    result_ref text,
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id),
    FOREIGN KEY (tenant_id, agent) REFERENCES agents(tenant_id, id),
    FOREIGN KEY (tenant_id, task,agent) REFERENCES tasks(tenant_id, id,receiver)
);
CREATE INDEX ON tool_calls (tenant_id, task);
CREATE INDEX ON tool_calls (tenant_id, agent);


-- Reliability
CREATE TABLE outbox (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    rev uuid,
    topic text NOT NULL,
    dedup_key text NOT NULL,
    body_ref text NOT NULL,
    available_at timestamptz NOT NULL,
    lease_until timestamptz,
    attempts int default 0 NOT NULL,
    sent_at timestamptz,
    UNIQUE (tenant_id, topic, dedup_key),
    FOREIGN KEY (tenant_id, rev) REFERENCES revisions(tenant_id, id)
);
CREATE INDEX ON outbox (tenant_id, rev);

CREATE TABLE audit (
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    actor uuid NOT NULL,
    task uuid,
    action text NOT NULL,
    details_ref text NOT NULL,
    trace_id text NOT NULL,
    FOREIGN KEY (tenant_id, actor) REFERENCES principals(tenant_id, id),
    FOREIGN KEY (tenant_id, task) REFERENCES tasks(tenant_id, id)
);
CREATE INDEX ON audit (tenant_id, actor);
CREATE INDEX ON audit (tenant_id, task);

CREATE INDEX ON tasks(tenant_id, context_id);
CREATE INDEX ON tasks(tenant_id, deadline) WHERE status IN ('queued','submitted','working');
CREATE INDEX ON outbox(tenant_id, available_at) WHERE sent_at IS NULL;
CREATE INDEX ON memory(tenant_id, expires_at);
CREATE INDEX ON audit(tenant_id, created_at);

CREATE FUNCTION check_memory() RETURNS trigger LANGUAGE plpgsql SET search_path=mutex_ai,pg_catalog AS $$
BEGIN
  IF NOT EXISTS (
    SELECT FROM sessions s JOIN agents a ON (a.tenant_id,a.id)=(s.tenant_id,s.agent)
    WHERE s.tenant_id=NEW.tenant_id AND s.id=NEW.session
      AND NEW.key=ANY(a.session_keys) AND NEW.expires_at<=s.expires_at
  ) THEN RAISE EXCEPTION 'invalid session key or lifetime' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER memory_guard BEFORE INSERT OR UPDATE ON memory FOR EACH ROW EXECUTE FUNCTION check_memory();

CREATE FUNCTION guard_task() RETURNS trigger LANGUAGE plpgsql SET search_path=mutex_ai,pg_catalog AS $$
BEGIN
  IF TG_OP='UPDATE' AND (NEW.id,NEW.tenant_id,NEW.parent,NEW.caller,NEW.receiver,NEW.rev,NEW.initiator,NEW.job_key,NEW.request_digest)
    IS DISTINCT FROM (OLD.id,OLD.tenant_id,OLD.parent,OLD.caller,OLD.receiver,OLD.rev,OLD.initiator,OLD.job_key,OLD.request_digest)
  THEN RAISE EXCEPTION 'immutable task identity'; END IF;
  IF NEW.parent IS NULL AND NOT EXISTS (
    SELECT FROM agents WHERE tenant_id=NEW.tenant_id AND id=NEW.receiver AND code IN ('C0','R0')
  ) THEN RAISE EXCEPTION 'invalid root' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER task_guard BEFORE INSERT OR UPDATE ON tasks FOR EACH ROW EXECUTE FUNCTION guard_task();

CREATE FUNCTION immutable_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'append-only table %',TG_TABLE_NAME; END $$;
CREATE TRIGGER protect_audit BEFORE UPDATE OR DELETE ON audit FOR EACH ROW EXECUTE FUNCTION immutable_row();
CREATE TRIGGER protect_revisions BEFORE UPDATE ON revisions FOR EACH ROW EXECUTE FUNCTION immutable_row();

-- Deny access without a trusted transaction-local tenant context.
DO $$
DECLARE tab text;
BEGIN
  FOREACH tab IN ARRAY ARRAY[
    'tenants',
    'principals',
    'roles',
    'memberships',
    'agents',
    'tool_grants',
    'routes',
    'work',
    'revisions',
    'tasks',
    'messages',
    'task_history',
    'artifacts',
    'sessions',
    'session_events',
    'memory',
    'knowledge',
    'tool_calls',
    'outbox',
    'audit'
  ] LOOP
    EXECUTE format('ALTER TABLE mutex_ai.%I ENABLE ROW LEVEL SECURITY', tab);
    EXECUTE format('ALTER TABLE mutex_ai.%I FORCE ROW LEVEL SECURITY', tab);
    EXECUTE format($p$CREATE POLICY tenant_scope ON mutex_ai.%I USING (%I = nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid)$p$, tab, CASE WHEN tab='tenants' THEN 'id' ELSE 'tenant_id' END);
  END LOOP;
END $$;
COMMIT;
