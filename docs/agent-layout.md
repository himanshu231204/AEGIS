# ADK package layout

The [registry](agent-registry.json) defines the roles and grants. The [agent definition guide](agent-definition.md) describes the planned factory. Each role has one reviewed instruction file. For deterministic roles it is a human-readable specification. Implement the checks in code and do not send those instructions to a model.

## Discovery

For the standard Python AgentLoader in google-adk 2.17.1, use one direct child package per independently discoverable agent. Point the loader at agents/operations or agents/lab. Keep these parent directories free of agent.py and root_agent.yaml so ADK treats them as collections. Keep helper packages outside these roots. Directory separation alone does not enforce access control.

| Path | Responsibility |
| --- | --- |
| agents/operations/ | 13 private operations entry points |
| agents/lab/ | Four isolated evaluation entry points |
| [B1 instructions](../agents/operations/b1_identity_analyst/instruction.md) | Role-specific behavior checked into Git |
| mutex_ai/ | Guarded factory and planned, workflow builders, callbacks and A2A adapters |
| mutex_ai/contracts/ | Existing private API and MCP contracts |
| docs/agent-registry.json | One source of truth for tools, delegation and state keys |

### Planned Python package for B1

In agents/operations/b1_identity_analyst/__init__.py:

```python
from . import agent
```

At trusted service startup use the [guarded factory](agent-safety.md#implemented-boundary). Publish only the fully assembled ADK app, with its plugins attached. Do not export a raw root_agent as a fallback. The example below assumes the deployment supplies authenticated dependencies.

```python
from mutex_ai.factory import create

async def build_app(authority, build_role):
    return await create("B1", zone="operations", authority=authority, builder=build_role)
```

The factory is responsible for loading Markdown. ADK does not infer the role, tool grants or graph from these files. mutex-ai uses Python entry points rather than the alternative native root_agent.yaml format. Select four coordinator graphs, four deterministic specialist implementations and nine LLM roles from the registry and approved graph design. Resolve model aliases from the routing profile. No secrets in the instruction files.

### Role directories

- [c0_commander](../agents/operations/c0_commander/instruction.md)
- [b0_blue_triage](../agents/operations/b0_blue_triage/instruction.md)
- [b1_identity_analyst](../agents/operations/b1_identity_analyst/instruction.md)
- [b2_host_and_workload_analyst](../agents/operations/b2_host_and_workload_analyst/instruction.md)
- [b3_network_and_api_analyst](../agents/operations/b3_network_and_api_analyst/instruction.md)
- [b4_cloud_and_exposure_analyst](../agents/operations/b4_cloud_and_exposure_analyst/instruction.md)
- [b5_response_planner](../agents/operations/b5_response_planner/instruction.md)
- [p0_purple_coordinator](../agents/operations/p0_purple_coordinator/instruction.md)
- [p1_evidence_reviewer](../agents/operations/p1_evidence_reviewer/instruction.md)
- [p2_remediation_planner](../agents/operations/p2_remediation_planner/instruction.md)
- [p3_independent_verifier](../agents/operations/p3_independent_verifier/instruction.md)
- [p4_fixture_curator](../agents/operations/p4_fixture_curator/instruction.md)
- [p5_regression_reviewer](../agents/operations/p5_regression_reviewer/instruction.md)
- [r0_lab_coordinator](../agents/lab/r0_lab_coordinator/instruction.md)
- [r1_fixture_runner](../agents/lab/r1_fixture_runner/instruction.md)
- [r2_policy_evaluator](../agents/lab/r2_policy_evaluator/instruction.md)
- [r3_task_quality_reviewer](../agents/lab/r3_task_quality_reviewer/instruction.md)

## Verification

Tested standard AgentLoader discovery and import against temporary Python packages at all 17 paths using ADK 2.17.1. These probes used stand-in objects and made no inference calls. The committed directories currently contain instructions only. Once entry points exist, test from the repository root with `adk web agents/operations` or `adk web agents/lab` in separate development environments. Use synthetic data. Never expose the development UI as the production A2A endpoint.

[Versioned loader source](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/cli/utils/agent_loader.py) · [ADK A2A example](https://adk.dev/a2a/quickstart-exposing/)
