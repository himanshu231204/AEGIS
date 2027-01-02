---
name: update-docs
description: >-
  Update the handbook, contributor instructions, runbooks and changelog without making unverified release claims.
---

# Update documentation

1. Read docs/README.md, docs/production-readiness.md and the affected design/implementation. Establish what is implemented, verified or planned.
2. Make changes focused and accurate. Document configuration defaults, permission boundaries, supported commands, recovery and known limitations as relevant.
3. Add new docs pages to the handbook index. Keep the AGENTS.md coding guidance authoritative; mirror companion assistant skill and reviewer bodies in both configurations.
4. Add a changelog.d fragment for the PR, not a direct edit to CHANGELOG.md. Stage the intended new docs with authorization so make docs can discover them.
5. Run make docs and make agent-config. Report broken links, unverified examples and any release claims that remain open.
