---
name: qa-regression-test
description: >-
  Use when reproducing an existing defect, protecting a fix against recurrence, or selecting regression checks from a mutex-ai change.
---

# Protect against regression

1. Read AGENTS.md and the relevant issue, contract and prior test evidence. For newly discovered defects follow the issue-first workflow; report sensitive defects privately under SECURITY.md. Do not open duplicate issues or fix unrelated defects.
2. Reproduce with a minimal reviewed synthetic fixture and write a failing assertion for the defect. Record exact command and expected failure. If reproduction is missing, report that uncertainty rather than invent evidence.
3. Apply the approved fix and rerun the same test unchanged. Include a paired normal scenario and adjacent boundary/error cases. For authorization and state transitions, verify denied actions and committed effects explicitly.
4. Run the affected module, make check and make smoke; use qa-integration-test for any required database/protocol evidence. Do not remove assertions, suppress failures or retry without investigating.
5. Report red/green results, test paths, scope, skipped checks, remaining risks and issue reference. Use verify-change for final checks.
