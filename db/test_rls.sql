-- Disposable database only. Run as a test administrator with CREATEROLE.
BEGIN;
CREATE ROLE mutex_ai_test_reader NOLOGIN NOBYPASSRLS;
GRANT USAGE ON SCHEMA mutex_ai TO mutex_ai_test_reader;
GRANT SELECT ON mutex_ai.tenants,mutex_ai.agents TO mutex_ai_test_reader;
SET LOCAL ROLE mutex_ai_test_reader;
DO $$
BEGIN
  IF (SELECT count(*) FROM mutex_ai.tenants)<>1 OR NOT EXISTS(SELECT FROM mutex_ai.agents) THEN
    RAISE EXCEPTION 'missing own records';
  END IF;
  PERFORM set_config('mutex_ai.tenant_id',gen_random_uuid()::text,true);
  IF EXISTS(SELECT FROM mutex_ai.tenants) OR EXISTS(SELECT FROM mutex_ai.agents) THEN
    RAISE EXCEPTION 'tenant leak';
  END IF;
  RAISE LOG 'PASSED restricted reader';
END $$;
ROLLBACK;
