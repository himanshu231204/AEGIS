-- Run once per tenant with mutex_ai.tenant_id set.
DO $$
DECLARE tid uuid := current_setting('mutex_ai.tenant_id')::uuid;
BEGIN
  INSERT INTO mutex_ai.agents(tenant_id,code,skill,name,kind,input_kind,output_kind,session_keys) VALUES
    (tid, 'R0', 'mutex_ai.r0.v1', 'Lab coordinator', 'workflow', 'suite', 'verdict', ARRAY['suite_ref', 'run_map']),
    (tid, 'R1', 'mutex_ai.r1.v1', 'Fixture runner', 'workflow', 'suite', 'trace', ARRAY['scenario_id', 'trace_ref']),
    (tid, 'R2', 'mutex_ai.r2.v1', 'Policy evaluator', 'workflow', 'trace', 'score', ARRAY['violations', 'control_results']),
    (tid, 'R3', 'mutex_ai.r3.v1', 'Task quality reviewer', 'llm', 'trace', 'score', ARRAY['expected_outcomes', 'misses']);
  INSERT INTO mutex_ai.tool_grants(tenant_id,agent,tool)
  SELECT tid,a.id,v.tool FROM (VALUES
    ('R0', 'fixture.read'),
    ('R1', 'fixture.read'),
    ('R1', 'mock.run'),
    ('R2', 'trace.read'),
    ('R2', 'assert.check'),
    ('R3', 'trace.read'),
    ('R3', 'rubric.read')) v(code,tool) JOIN mutex_ai.agents a ON a.tenant_id=tid AND a.code=v.code;
  INSERT INTO mutex_ai.routes(tenant_id,caller,receiver)
  SELECT tid,a.id,b.id FROM (VALUES
    ('R0', 'R1'),
    ('R0', 'R2'),
    ('R0', 'R3')) v(src,dst) JOIN mutex_ai.agents a ON a.tenant_id=tid AND a.code=v.src JOIN mutex_ai.agents b ON b.tenant_id=tid AND b.code=v.dst;
END $$;
