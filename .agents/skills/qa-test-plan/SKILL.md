---
name: qa-test-plan
description: >-
  Use when planning tests for a mutex-ai change or reviewing acceptance criteria; map risk to executable tests without granting access.
---

# Plan QA for a change

1. Read AGENTS.md, docs/testing-strategy.md, docs/qa-agent-toolkit.md and the assigned acceptance criteria. Inspect the diff and affected contracts; distinguish delivered behavior from proposed behavior.
2. Map each requirement to changed paths, a synthetic fixture, observable expected behavior and a likely existing test module. Include success, denial, malformed input, duplicate delivery and interruption where applicable. Identify which gates need independent evidence.
3. Identify the smallest valid test scope and prerequisites; name unavailable suites as blocked, not passed. Do not invent a new suite or external service when an existing local check covers the case.
4. Return a matrix of requirement, risk, fixture, test, expected result and command. Identify P0 authorization, tenant/lab isolation, audit and committed-effect checks separately from AI quality. Ask for missing acceptance criteria rather than decide security policy.
5. For code changes use test-driven-development and implement-issue; for execution use verify-change or the relevant QA skill. Do not edit production resources, change grants or create a PR from planning alone.
