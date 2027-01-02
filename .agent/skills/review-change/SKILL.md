---
name: review-change
description: >-
  Review a change without editing files, focusing on correctness, architecture, authorization, tests and regressions.
---

# Review a change

1. Read the issue, changed paths and relevant repository contracts. Inspect the supplied diff or use read-only repository inspection.
2. Compare implementation against acceptance criteria and existing invariants. Check input validation, tenant and zone isolation, grant scope, revision and lease checks, cancellation, audit behavior and backwards compatibility.
3. Inspect test assertions and negative coverage rather than relying on names or reported success. Identify missing evidence and unresolved release gates.
4. Report findings in descending severity with file and line, expected invariant, observed behavior, impact and a bounded correction. Avoid sensitive data and operational attack instructions.
5. Do not edit, commit or publish during a review. Clearly identify unavailable paths, test output or context. No findings means no issues found within the inspected scope, not production certification.
