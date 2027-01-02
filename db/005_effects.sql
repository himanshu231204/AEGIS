-- Apply after 004 in each zone. Existing unconfirmed reservations stay unresolved.
BEGIN;
SET LOCAL search_path=mutex_ai,pg_catalog;
CREATE TABLE effect_results (
    tenant_id uuid NOT NULL,
    task uuid NOT NULL,
    effect_key text NOT NULL,
    operation text NOT NULL,
    request_digest text NOT NULL,
    result jsonb NOT NULL CHECK(jsonb_typeof(result)='object'),
    PRIMARY KEY (tenant_id,task,effect_key),
    FOREIGN KEY (tenant_id,task,effect_key)
        REFERENCES execution_effects(tenant_id,task,effect_key)
);
ALTER TABLE effect_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE effect_results FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON effect_results USING
    (tenant_id=nullif(current_setting('mutex_ai.tenant_id',true),'')::uuid);
CREATE TRIGGER protect_effect_results BEFORE UPDATE OR DELETE ON effect_results
    FOR EACH ROW EXECUTE FUNCTION immutable_row();
COMMIT;
