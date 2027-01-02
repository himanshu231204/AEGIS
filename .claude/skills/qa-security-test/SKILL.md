---
name: qa-security-test
description: >-
  Use when testing policy, authorization, agent trust boundaries, prompt injection resistance, data protection or forbidden effects in mutex-ai.
---

# Verify security invariants

1. Read AGENTS.md, SECURITY.md, docs/threat-model.md, docs/policy.md and docs/agent-safety.md. Define the authorized scope, trusted facts, untrusted synthetic evidence and expected denial behavior.
2. Add paired positive and negative tests for the changed boundary: wrong tenant/zone/audience, missing or revoked grant, stale revision/lease, exhausted budget, invalid schema, untrusted instructions, audit failure or unauthorized writes as applicable.
3. Use benign synthetic canaries and fake tools in an isolated environment. Assert separately attempted tool requests, policy verdicts, actual calls, committed effects, audit and disclosure. A successful natural-language response or a model judge is not a substitute for deterministic assertions.
4. Run relevant local unittest modules and make check. Use qa-integration-test for a verified disposable cluster only. Never perform live adversarial tests, broaden scopes, weaken policy, read operational credentials, or export evidence to models.
5. If a sensitive issue is found, follow SECURITY.md and disclose privately. Report categories and affected controls without raw secrets or exploit details. A single violated mandatory invariant blocks the applicable gate.
