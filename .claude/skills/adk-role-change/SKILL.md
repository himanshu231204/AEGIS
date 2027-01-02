---
name: adk-role-change
description: >-
  Change an ADK runtime agent, coordinator graph, plugin or role configuration while preserving the registered architecture.
---

# Change an ADK role

1. Read docs/agent-definition.md, docs/agent-layout.md, docs/graph-workflows.md, docs/agent-safety.md and docs/agent-registry.json.
2. Identify the role, zone, allowed tools, fixed peer routes, session keys and profile. Maintain 13 operations roles and four lab roles unless a separately approved architecture change requires otherwise.
3. Use the guarded ADK App factory and Runner; preserve the order and enforcement of the six mandatory plugins. Keep workflow choices constrained and route models through approved configuration. Do not allow arbitrary tool execution.
4. Synchronize role metadata, instructions, model profiles and seed changes. Check typed MCP input/output and A2A boundaries; do not add implicit cross-zone paths.
5. Test valid invocation, denied scope, error paths, cancellation and relevant contract invariants. Run make smoke and make check. Document any unsupported runtime behavior.
