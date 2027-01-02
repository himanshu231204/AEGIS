---
name: implement-issue
description: >-
  Implement a scoped GitHub issue using the repository's design, acceptance criteria and verification workflow.
---

# Implement an issue

1. Read AGENTS.md, the issue (or the supplied issue text), linked dependencies and relevant design documents. If issue details or required approvals are missing, request them.
2. Inspect the working tree. Identify the smallest coherent change, affected contracts, tests, and dependencies. Distinguish existing implementation from planned behavior.
3. Implement within the accepted scope. Keep runtime policy gates, tenant isolation and ADK/A2A contracts intact.
4. Add positive and negative tests, update documentation and add a changelog.d fragment. Use synthetic fixtures.
5. Run the verification skill and request an independent read-only review where available. Report changed paths, acceptance criteria evidence, commands, failures, skips and blockers.
6. Leave issue closure, PR creation, pushes and publishing to separately authorized actions.
