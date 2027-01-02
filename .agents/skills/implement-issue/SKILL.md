---
name: implement-issue
description: >-
  Implement a scoped GitHub issue using the repository's design, acceptance criteria and verification workflow.
---

# Implement an issue

1. Read AGENTS.md, the issue (or the supplied issue text), linked dependencies and relevant design documents. If issue details or required approvals are missing, request them.
2. Inspect the working tree. Identify the smallest coherent change, affected contracts, tests, and dependencies. Distinguish existing implementation from planned behavior.
3. Implement within the accepted scope. Keep runtime policy gates, tenant isolation and ADK/A2A contracts intact.
4. If you find a separate bug, open an issue for it first, as AGENTS.md describes under "Bugs found during work". Do not fold an unrelated fix into this change.
5. Add positive and negative tests, update documentation and add a changelog.d fragment. Use synthetic fixtures.
6. Run the verification skill and request an independent read-only review where available. Report changed paths, acceptance criteria evidence, commands, failures, skips and blockers.
7. Leave issue closure, PR creation, pushes and publishing to separately authorized actions.
