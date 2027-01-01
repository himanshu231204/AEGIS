-- Disposable database only. Run as a test administrator with CREATEROLE.
BEGIN;
CREATE ROLE aegis_test_reader NOLOGIN NOBYPASSRLS;
GRANT USAGE ON SCHEMA aegis TO aegis_test_reader;
GRANT SELECT ON aegis.tenants,aegis.agents TO aegis_test_reader;
SET LOCAL ROLE aegis_test_reader;
DO $$
BEGIN
  IF (SELECT count(*) FROM aegis.tenants)<>1 OR NOT EXISTS(SELECT FROM aegis.agents) THEN
    RAISE EXCEPTION 'missing own records';
  END IF;
  PERFORM set_config('aegis.tenant_id',gen_random_uuid()::text,true);
  IF EXISTS(SELECT FROM aegis.tenants) OR EXISTS(SELECT FROM aegis.agents) THEN
    RAISE EXCEPTION 'tenant leak';
  END IF;
  RAISE LOG 'PASSED restricted reader';
END $$;
ROLLBACK;
