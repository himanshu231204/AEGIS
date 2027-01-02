-- Operations only. Apply after 006. Lists cases without scanning closed history.
BEGIN;
SET LOCAL search_path=mutex_ai,pg_catalog;
-- Newest cases in one state. Open cases already use one_open_case from 006.
CREATE INDEX work_by_state ON work(tenant_id,state,created_at DESC,id DESC);
-- Every case of one asset, including closed ones.
CREATE INDEX case_by_asset ON case_control(tenant_id,asset);
COMMIT;
