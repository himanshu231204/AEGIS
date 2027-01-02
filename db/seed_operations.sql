-- Run once per tenant with mutex_ai.tenant_id set.
DO $$
DECLARE tid uuid := current_setting('mutex_ai.tenant_id')::uuid;
BEGIN
  INSERT INTO mutex_ai.agents(tenant_id,code,skill,name,kind,input_kind,output_kind,session_keys) VALUES
    (tid, 'C0', 'mutex_ai.c0.v1', 'Commander', 'workflow', 'case', 'summary', ARRAY['scope', 'deadlines', 'task_map']),
    (tid, 'B0', 'mutex_ai.b0.v1', 'Blue triage', 'workflow', 'dispatch', 'assessment', ARRAY['source_health', 'branches']),
    (tid, 'B1', 'mutex_ai.b1.v1', 'Identity analyst', 'llm', 'slice', 'observation', ARRAY['signin_refs', 'session_refs']),
    (tid, 'B2', 'mutex_ai.b2.v1', 'Host and workload analyst', 'llm', 'slice', 'observation', ARRAY['host_refs', 'image_refs']),
    (tid, 'B3', 'mutex_ai.b3.v1', 'Network and API analyst', 'llm', 'slice', 'observation', ARRAY['traffic_refs', 'baseline']),
    (tid, 'B4', 'mutex_ai.b4.v1', 'Cloud and exposure analyst', 'llm', 'slice', 'observation', ARRAY['resource_refs', 'advisory_refs']),
    (tid, 'B5', 'mutex_ai.b5.v1', 'Response planner', 'llm', 'assessment', 'proposal', ARRAY['candidate', 'expiry']),
    (tid, 'P0', 'mutex_ai.p0.v1', 'Purple coordinator', 'workflow', 'dispatch', 'review', ARRAY['phase', 'review_refs']),
    (tid, 'P1', 'mutex_ai.p1.v1', 'Evidence reviewer', 'llm', 'assessment', 'review', ARRAY['supported_claims', 'gaps']),
    (tid, 'P2', 'mutex_ai.p2.v1', 'Remediation planner', 'llm', 'review', 'proposal', ARRAY['build_ref', 'rollback_ref']),
    (tid, 'P3', 'mutex_ai.p3.v1', 'Independent verifier', 'workflow', 'verify', 'verification', ARRAY['post_change_refs', 'checks']),
    (tid, 'P4', 'mutex_ai.p4.v1', 'Fixture curator', 'workflow', 'review', 'draft', ARRAY['draft_ref', 'review_state']),
    (tid, 'P5', 'mutex_ai.p5.v1', 'Regression reviewer', 'llm', 'verdict', 'review', ARRAY['failures', 'rule_draft']);
  INSERT INTO mutex_ai.tool_grants(tenant_id,agent,tool)
  SELECT tid,a.id,v.tool FROM (VALUES
    ('C0', 'case.snapshot'),
    ('C0', 'case.route'),
    ('B0', 'case.snapshot'),
    ('B0', 'asset.read'),
    ('B1', 'identity.read'),
    ('B1', 'asset.read'),
    ('B2', 'endpoint.read'),
    ('B2', 'workload.read'),
    ('B3', 'flow.read'),
    ('B3', 'service.read'),
    ('B4', 'cloud.read'),
    ('B4', 'finding.read'),
    ('B4', 'advisory.read'),
    ('B5', 'playbook.read'),
    ('B5', 'asset.read'),
    ('P0', 'case.snapshot'),
    ('P0', 'case.route'),
    ('P1', 'evidence.read'),
    ('P1', 'asset.read'),
    ('P1', 'advisory.read'),
    ('P2', 'release.read'),
    ('P2', 'playbook.read'),
    ('P2', 'advisory.read'),
    ('P3', 'receipt.read'),
    ('P3', 'health.read'),
    ('P3', 'release.read'),
    ('P3', 'finding.read'),
    ('P4', 'fixture.redact'),
    ('P4', 'fixture.stage'),
    ('P5', 'verdict.read'),
    ('P5', 'rule.read')) v(code,tool) JOIN mutex_ai.agents a ON a.tenant_id=tid AND a.code=v.code;
  INSERT INTO mutex_ai.routes(tenant_id,caller,receiver)
  SELECT tid,a.id,b.id FROM (VALUES
    ('C0', 'B0'),
    ('C0', 'P0'),
    ('B0', 'B1'),
    ('B0', 'B2'),
    ('B0', 'B3'),
    ('B0', 'B4'),
    ('B0', 'B5'),
    ('P0', 'P1'),
    ('P0', 'P2'),
    ('P0', 'P3'),
    ('P0', 'P4'),
    ('P0', 'P5')) v(src,dst) JOIN mutex_ai.agents a ON a.tenant_id=tid AND a.code=v.src JOIN mutex_ai.agents b ON b.tenant_id=tid AND b.code=v.dst;
END $$;
