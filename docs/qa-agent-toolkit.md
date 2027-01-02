# mutex-ai QA Agent Toolkit

Repository-level skills for Codex, Antigravity and Claude Code. They guide contributors through test planning, deterministic verification, isolated security testing, quality evaluation and release evidence. They are not additional ADK runtime roles, an autonomous execution service, a sandbox, a cloud testing integration or part of the installed Python wheel.

## Setup and invocation

Start from a trusted checkout with the locked Python 3.12 environment: run make sync smoke. No model key, external testing service or operational account is needed for the offline tests. See [agentic coding](agentic-coding.md) for client configuration and Superpowers prerequisites. Skills use the existing unittest stack and existing Make targets.

The shared customization root has moved from legacy .agent to .agents so both Codex and Antigravity discover the same skills. Claude Code retains identical copies in .claude/skills. Reopen the workspace after updating. Keep only one Antigravity customization root. Preserve any ignored personal notes under .agent/local or move them manually to .agents/local; neither is part of the shared configuration. Do not copy old customizations over the updated files.

| Client | Example invocation |
| --- | --- |
| Codex | Mention $qa-test-plan or select it from the skill picker, then supply the change or acceptance criteria |
| Antigravity | /qa-test-plan with the change or acceptance criteria |
| Claude Code | /qa-test-plan with the change or acceptance criteria |

The Antigravity and Claude reviewer agents remain read-only. Codex uses the common skills and AGENTS.md; this change does not add Codex-specific privileged custom reviewers. Check client discovery and permissions before using a skill. Client installations and automatic skill trigger behavior are not verified by repository tests.

## Skill inventory

| Skill | When to use | Evidence expected |
| --- | --- | --- |
| qa-test-plan | Before implementing a feature or fix | Requirement-to-test matrix with risks, fixtures, expected results and selected commands |
| qa-unit-test | Deterministic contracts and runtime changes | Red/green result and local regression coverage |
| qa-integration-test | Database, SDK, A2A, MCP and connectors | Interoperability, denied operations, isolation and interruption evidence |
| qa-security-test | Policy, prompt trust and sensitive boundaries | Attempted vs executed effects, authorization verdicts and audit |
| qa-agent-evaluation | Roles, decision logic and workflows | Paired reviewed fixtures, hard assertions, quality metrics and limitations |
| qa-regression-test | Reproducing and protecting fixes | Minimal failing case, same assertion after fix and broader verification |
| qa-performance-test | Callback cost, contention and throughput | Measured baseline, samples, latency, safety outcomes and limitations |
| qa-release-quality-gate | Development evidence and candidate review | Exact command/status record, scope, exclusions and open G1–G7 gates |

The existing implement-issue, verify-change, review-change and prepare-release skills remain authoritative for the respective issue, verification, review and release procedures. The specialist skills extend them without granting permissions.

## Daily workflow

1. Read AGENTS.md, the issue or acceptance criteria and relevant contracts. Load Superpowers TDD and verification skills if installed; otherwise use the documented process manually.
2. Invoke qa-test-plan. Select the specialist skills appropriate to the change. Write a failing test first for a defect or new behavior and verify the failure is the intended one.
3. Implement the smallest scoped change. For unrelated defects follow the issue-first process; use SECURITY.md for sensitive reports.
4. Run the focused test unchanged, then the applicable broader checks. Ask a read-only reviewer to inspect evidence where available.
5. Record actual results and skips. For an applicable mandatory check, a blocked, skipped or failed scenario leaves the gate open. Do not alter assertions or disable policy to pass.

Example: for an authorization change, use qa-test-plan, qa-security-test and qa-regression-test. Test an allowed request and each affected denied boundary with synthetic inputs; assert the policy verdict and actual effects independently. Run relevant local tests, then the disposable database suite if required and authorized. Never infer permission from model output.

## Offline QA command

From a synced checkout with no .env and no database, benchmark or failover opt-in variables:

```sh
make -s qa
```

The [runner](../scripts/qa.py) sequentially invokes make check, make smoke and the locked pre-commit command. It sets UV_OFFLINE=1, streams command output to stderr and emits a JSON summary to stdout. It does not change dependencies, create databases, invoke a cloud evaluator or publish anything. Do not use it as an OS network sandbox. Tests and existing hooks are trusted repository code; use a clean dedicated development environment.

The JSON `status` is `pass`, `fail` or `blocked`. Read it to tell a failed check from a blocked run: Make exits with 2 for both, so `make qa` only distinguishes zero from nonzero. Call the runner directly when a script needs separate exit codes:

```sh
uv run --locked python scripts/qa.py
```

The runner exits with 0 when all three commands succeeded in offline development scope, 1 when a command failed or could not launch, and 2 when it was blocked before execution. It drops flags inherited from a parent `make`, so `make -i qa` still reports a failed check in the JSON, although Make itself then exits with 0.

The runner refuses .env or the presence of MUTEX_AI_TEST_ADMIN_DSN, MUTEX_AI_FAILOVER_SSH or MUTEX_AI_BENCHMARK (even empty values). It does not read their values into the report. Use a verified disposable cluster and the existing integration command separately; never simply unset safeguards to run against operational infrastructure.

JSON schema version 1 contains scope, status, release_qualified (always false), excluded, note, blockers and checks. When executed it also records revision (commit and dirty flag, null if Git is unavailable), platform and Python version. Each ordered check records command, status, exit_code and duration_ms. The script continues after individual command errors to collect evidence. Raw logs and credentials are not included. Command success does not imply all discovered tests ran: inspect unittest summaries and report skipped tests explicitly. A dirty tree, unknown commit or missing evidence cannot qualify an immutable release.

To preserve private local evidence, redirect stdout to an ignored local path, for example .agents/local/qa-report.json, after creating that directory. Inspect stderr separately; do not publish private logs or credentials. No report is committed or uploaded by the runner.

## Coverage by trigger

| Trigger | Required scope |
| --- | --- |
| During coding | Focused red/green tests and affected contracts |
| Before PR | make qa and applicable negative cases; report skipped checks |
| Runtime or database changes | Verified disposable make integration on both zones and relevant benchmark; offline checks alone are insufficient |
| Agent behavior changes | Reviewed synthetic fixture replay, hard invariants and paired quality evidence when the harness is implemented |
| Release candidate | Package and reviewed dependency inventory, recovery, qualification and all applicable [production gates](production-readiness.md) |

Coverage.py, Hypothesis, mutation testing, Schemathesis, OpenAgent Eval integration and broader performance/chaos suites remain proposed extensions, not installed dependencies or available Make targets. Add them incrementally through reviewed issues, dependency locks and tests. No new package or external MCP service is required by the toolkit.

## Maintainer checks

Keep skills and descriptions identical in the two roots. Update the expected inventory in the [checker](../scripts/check_agent_config.py) and associated [tests](../tests/scripts/test_agent_config.py) together. Legacy customizations (other than ignored local notes) are rejected to avoid ambiguous discovery. Run make agent-config, make docs and make qa. Changes to the evidence runner also need its [unit tests](../tests/scripts/test_qa.py). This validates repository files and command orchestration, not the behaviour of an installed assistant.

The toolkit preserves the existing [security boundaries](agent-safety.md), [test strategy](testing-strategy.md) and [release gates](production-readiness.md). It does not approve a pilot, broaden tool authority, alter runtime roles or establish a production SLO.
