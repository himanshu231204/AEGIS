---
name: qa-unit-test
description: >-
  Use when adding or changing deterministic Python tests, contracts, registry validation or local runtime logic in mutex-ai.
---

# Write and run unit tests

1. Read AGENTS.md, docs/development.md and the affected tests. Use the locked Python 3.12 environment and the existing unittest suite. Use local doubles, synthetic fixtures and fake clocks; no real model or service requests.
2. State the expected behavior and write a narrowly scoped failing test first. Run it with uv run --locked python -m unittest <module>.<TestClass>.<test_method> -v; verify the failure is for the intended reason.
3. Implement the smallest accepted correction using implement-issue. Cover boundary values, denied paths, malformed input and observable side effects. Assert actual calls or committed effects rather than trusting a model string or mock that cannot fail.
4. Run the focused test, module and make check. Report exact counts and skips. For new dependencies, first obtain dependency-review approval; Hypothesis and mutation testing are not in the existing locked stack.
5. Keep existing assertions intact, do not change contracts for convenience and do not report a skipped test as a pass.
