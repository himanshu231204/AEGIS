-- Disposable seeded tenant only. SET mutex_ai.tenant_id before running.
BEGIN;
SET LOCAL search_path=mutex_ai,pg_catalog;
DO $$
DECLARE
  tid uuid := current_setting('mutex_ai.tenant_id')::uuid;
  actor uuid; root_id uuid; rev_id uuid; scope_id uuid; task_id uuid; sess uuid;
  child_id uuid; key_name text; other uuid := gen_random_uuid();
  asset_id uuid; policy_id uuid; proposal_id uuid; reviewer_id uuid; approval_id uuid;
BEGIN
  SELECT id,session_keys[1] INTO STRICT root_id,key_name FROM agents WHERE tenant_id=tid AND code IN ('C0','R0');
  SELECT receiver INTO STRICT child_id FROM routes WHERE tenant_id=tid AND caller=root_id ORDER BY receiver LIMIT 1;
  INSERT INTO principals(tenant_id,subject,kind) VALUES(tid,'test-service','service') RETURNING id INTO actor;
  INSERT INTO work(tenant_id,reference,owner,state) VALUES(tid,'example',actor,'open') RETURNING id INTO scope_id;
  INSERT INTO revisions(tenant_id,scope,version,snapshot_ref) VALUES(tid,scope_id,1,'snapshot') RETURNING id INTO rev_id;
  INSERT INTO tasks(tenant_id,rev,receiver,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status)
    VALUES(tid,rev_id,root_id,actor,'root','digest','endpoint','card',now()+interval '1 minute','queued') RETURNING id INTO task_id;
  INSERT INTO tasks(tenant_id,rev,receiver,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status,parent,caller)
    VALUES(tid,rev_id,child_id,actor,'child','digest','endpoint','card',now()+interval '1 minute','queued',task_id,root_id);
  BEGIN
    INSERT INTO tasks(tenant_id,rev,receiver,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status,parent,caller)
      VALUES(tid,rev_id,root_id,actor,'forbidden','digest','endpoint','card',now()+interval '1 minute','queued',task_id,root_id);
    RAISE EXCEPTION 'invalid route accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  BEGIN
    INSERT INTO tasks(tenant_id,rev,receiver,initiator,job_key,request_digest,endpoint_key,card_digest,deadline,status)
      VALUES(tid,rev_id,root_id,actor,'root','digest','endpoint','card',now()+interval '1 minute','queued');
    RAISE EXCEPTION 'duplicate accepted';
  EXCEPTION WHEN unique_violation THEN NULL; END;
  INSERT INTO sessions(tenant_id,task,agent,adk_session,expires_at) VALUES(tid,task_id,root_id,'example',now()+interval '1 hour') RETURNING id INTO sess;
  INSERT INTO memory(tenant_id,session,key,value_ref,expires_at) VALUES(tid,sess,key_name,'safe',now()+interval '30 minutes');
  BEGIN
    INSERT INTO memory(tenant_id,session,key,value_ref,expires_at) VALUES(tid,sess,'forbidden','bad',now());
    RAISE EXCEPTION 'unknown key accepted';
  EXCEPTION WHEN check_violation THEN NULL; END;
  PERFORM set_config('mutex_ai.tenant_id',other::text,true);
  INSERT INTO tenants(id,name) VALUES(other,'other');
  BEGIN
    INSERT INTO work(tenant_id,reference,owner,state) VALUES(other,'cross-tenant',actor,'open');
    RAISE EXCEPTION 'cross-tenant owner accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  PERFORM set_config('mutex_ai.tenant_id',tid::text,true);
  IF to_regclass('mutex_ai.proposals') IS NOT NULL THEN
    INSERT INTO principals(tenant_id,subject,kind) VALUES(tid,'reviewer','human') RETURNING id INTO reviewer_id;
    INSERT INTO assets(tenant_id,external_key,owner,criticality) VALUES(tid,'example',actor,'low') RETURNING id INTO asset_id;
    INSERT INTO policies(tenant_id,name,version,document_ref) VALUES(tid,'policy',1,'policy-ref') RETURNING id INTO policy_id;
    INSERT INTO proposals(tenant_id,rev,asset,policy,requester,task,playbook,parameters_ref,digest,recovery_ref,expires_at)
      VALUES(tid,rev_id,asset_id,policy_id,actor,task_id,'test','params','digest','restore',now()+interval '2 hours') RETURNING id INTO proposal_id;
    BEGIN
      INSERT INTO approvals(tenant_id,proposal,requester,reviewer,decision,valid_until) VALUES(tid,proposal_id,actor,actor,'approve',now()+interval '1 hour');
      RAISE EXCEPTION 'self approval accepted';
    EXCEPTION WHEN check_violation THEN NULL; END;
    INSERT INTO approvals(tenant_id,proposal,requester,reviewer,decision,valid_until)
      VALUES(tid,proposal_id,actor,reviewer_id,'deny',now()+interval '1 hour') RETURNING id INTO approval_id;
    BEGIN
      INSERT INTO authorizations(tenant_id,proposal,approval,mode,expires_at) VALUES(tid,proposal_id,approval_id,'reviewed',now()+interval '5 minutes');
      RAISE EXCEPTION 'denial accepted';
    EXCEPTION WHEN check_violation THEN NULL; END;
  END IF;
  RAISE LOG 'PASSED integrity checks';
END $$;
ROLLBACK;
