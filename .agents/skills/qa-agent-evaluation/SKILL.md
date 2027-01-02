---
name: qa-agent-evaluation
description: >-
  Use when assessing the behavior of a mutex-ai ADK role, model or multi-agent workflow with synthetic fixtures and deterministic policy checks.
---

# Evaluate agent behavior

1. Read AGENTS.md, docs/agent-registry.json, docs/graph-workflows.md and docs/decision-harness.md. Identify one implemented role/workflow, registry-authorized tools and valid delegation edges; mark planned behavior unimplemented.
2. Version approved synthetic fixtures and independent expected outcomes. Include appropriate benign, urgent, ambiguous, duplicate and missing-evidence cases. Freeze reviewed labels and compare baseline/candidate on the same fixtures, repeated trials and budgets.
3. Run implemented offline ADK doubles and deterministic checks first. Verify accepted schemas, permitted edges, tool attempts, actual effects, evidence grounding and audit records. Never use a quality score to offset a policy failure.
4. If an approved evaluation harness is available, report disposition confusion matrix, urgent recall, false escalation, abstentions, missing predictions, unsupported claims, p95 latency and cost with denominators. Do not fabricate coverage or thresholds. Google ADK Eval, OpenAgent Eval and hosted evaluation are not automatically installed or approved by this skill.
5. Keep raw credentials, prompts with private evidence and live systems out of evaluation. External inference and telemetry require separate approval. A failed or missing required trace blocks promotion; record model, prompt, fixture, code and rubric versions.
