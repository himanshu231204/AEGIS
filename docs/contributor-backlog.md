# Contributor backlog

[Roadmap](roadmap.md) · [Tracking issue](https://github.com/himanshu231204/mutex-ai/issues/1) · [Live milestone progress](https://github.com/himanshu231204/mutex-ai/milestones) · [Contribution guide](../CONTRIBUTING.md)

Choose an unassigned [good first issue](https://github.com/himanshu231204/mutex-ai/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) or check the prerequisites below. Comment on the issue to coordinate before starting. Link your pull request to the specific task and include test evidence.

Milestones group parallel work after Phase 0. The product stages in the roadmap describe release outcomes. Follow the issue links for current status and acceptance criteria. A dash means the task has no prerequisite issues.

The [case service](case-service.md) is implemented as an experimental library. [#133](https://github.com/himanshu231204/mutex-ai/issues/133) covers the host that runs it, which the M05 demo needs. Its other [remaining work](case-service.md#not-built) has no issues yet.

The proposed [Integration Platform work packages](https://github.com/himanshu231204/mutex-ai/blob/0f372b4e65b7bf2b5ada4aaf5f5bf760e7bcfa0e/.superpowers/plans/2027-01-02-integration-platform.md) map to existing M01–M07/M10 dependencies. The design is merged as a proposal and nothing in it is implemented. [M11](https://github.com/himanshu231204/mutex-ai/milestone/11) tracks the packages. These existing issues carry a design note:

| Issues | What the design affects |
| --- | --- |
| [#55](https://github.com/himanshu231204/mutex-ai/issues/55) | Needs the case service host in [#133](https://github.com/himanshu231204/mutex-ai/issues/133) |
| [#61](https://github.com/himanshu231204/mutex-ai/issues/61), [#62](https://github.com/himanshu231204/mutex-ai/issues/62) | Event writes hold the tenant lock. The coverage view also feeds the proposed API |
| [#65](https://github.com/himanshu231204/mutex-ai/issues/65) | Findings cannot be cited as evidence until the schema changes |
| [#72](https://github.com/himanshu231204/mutex-ai/issues/72), [#91](https://github.com/himanshu231204/mutex-ai/issues/91) | Case reviews stay separate from action approvals |
| [#107](https://github.com/himanshu231204/mutex-ai/issues/107), [#108](https://github.com/himanshu231204/mutex-ai/issues/108) | Add gateway load and integration health once the gateway exists |

## [M01 · Runtime and role registry](https://github.com/himanshu231204/mutex-ai/milestone/1)

Start all 17 guarded ADK roles from validated configuration and versioned instructions.

| Task | Work | Depends on |
| --- | --- | --- |
| [#10 Validate the role registry before building any ADK App](https://github.com/himanshu231204/mutex-ai/issues/10) | Implementation | — |
| [#11 Check every instruction file against the registry](https://github.com/himanshu231204/mutex-ai/issues/11) | Verification · Starter | — |
| [#12 Bind reviewed instruction versions to each task](https://github.com/himanshu231204/mutex-ai/issues/12) | Implementation | [#10](https://github.com/himanshu231204/mutex-ai/issues/10) |
| [#13 Validate role-specific input and output at the Runner boundary](https://github.com/himanshu231204/mutex-ai/issues/13) | Implementation | [#10](https://github.com/himanshu231204/mutex-ai/issues/10) |
| [#14 Bind exact tool implementations to each role](https://github.com/himanshu231204/mutex-ai/issues/14) | Implementation | [#10](https://github.com/himanshu231204/mutex-ai/issues/10) |
| [#15 Build a shared ADK workflow constructor for deterministic roles](https://github.com/himanshu231204/mutex-ai/issues/15) | Implementation | [#10](https://github.com/himanshu231204/mutex-ai/issues/10) |
| [#16 Build the nine model-backed specialist Apps](https://github.com/himanshu231204/mutex-ai/issues/16) | Implementation | [#12](https://github.com/himanshu231204/mutex-ai/issues/12), [#13](https://github.com/himanshu231204/mutex-ai/issues/13), [#14](https://github.com/himanshu231204/mutex-ai/issues/14) |
| [#17 Add a zone-aware ADK application loader](https://github.com/himanshu231204/mutex-ai/issues/17) | Implementation | [#15](https://github.com/himanshu231204/mutex-ai/issues/15), [#16](https://github.com/himanshu231204/mutex-ai/issues/16) |
| [#18 Test guarded Runner lifecycle and concurrent task isolation](https://github.com/himanshu231204/mutex-ai/issues/18) | Verification | [#17](https://github.com/himanshu231204/mutex-ai/issues/17) |
| [#19 Document how to add a role without changing runtime boundaries](https://github.com/himanshu231204/mutex-ai/issues/19) | Docs · Starter | — |

## [M02 · PostgreSQL sessions and context](https://github.com/himanshu231204/mutex-ai/milestone/2)

Resume authorized tasks without leaking state across tenants, roles or revisions.

| Task | Work | Depends on |
| --- | --- | --- |
| [#20 Provision isolated PostgreSQL stores for ADK sessions](https://github.com/himanshu231204/mutex-ai/issues/20) | Implementation | — |
| [#21 Bind native ADK sessions to durable task ownership](https://github.com/himanshu231204/mutex-ai/issues/21) | Implementation | [#20](https://github.com/himanshu231204/mutex-ai/issues/20) |
| [#22 Implement scoped session lookup and listing](https://github.com/himanshu231204/mutex-ai/issues/22) | Implementation | [#21](https://github.com/himanshu231204/mutex-ai/issues/21) |
| [#23 Make concurrent ADK event appends safe to retry](https://github.com/himanshu231204/mutex-ai/issues/23) | Implementation | [#21](https://github.com/himanshu231204/mutex-ai/issues/21) |
| [#24 Enforce role-private session keys across restarts](https://github.com/himanshu231204/mutex-ai/issues/24) | Implementation | [#21](https://github.com/himanshu231204/mutex-ai/issues/21) |
| [#25 Enforce session retention and scoped deletion](https://github.com/himanshu231204/mutex-ai/issues/25) | Implementation | [#22](https://github.com/himanshu231204/mutex-ai/issues/22) |
| [#26 Test tenant context reset when connection pools are reused](https://github.com/himanshu231204/mutex-ai/issues/26) | Verification | [#20](https://github.com/himanshu231204/mutex-ai/issues/20) |
| [#27 Build a scoped evidence context for a single ADK invocation](https://github.com/himanshu231204/mutex-ai/issues/27) | Implementation | [#21](https://github.com/himanshu231204/mutex-ai/issues/21), [#24](https://github.com/himanshu231204/mutex-ai/issues/24) |
| [#28 Apply model context limits without losing mandatory evidence](https://github.com/himanshu231204/mutex-ai/issues/28) | Implementation | [#27](https://github.com/himanshu231204/mutex-ai/issues/27) |
| [#29 Prove durable session recovery after a worker restart](https://github.com/himanshu231204/mutex-ai/issues/29) | Verification | [#23](https://github.com/himanshu231204/mutex-ai/issues/23), [#24](https://github.com/himanshu231204/mutex-ai/issues/24) |

## [M03 · Authenticated A2A transport](https://github.com/himanshu231204/mutex-ai/milestone/3)

Deliver private A2A 1.0 HTTP+JSON handoffs with durable tasks, identity and recovery.

| Task | Work | Depends on |
| --- | --- | --- |
| [#30 Generate a private A2A Agent Card for every role](https://github.com/himanshu231204/mutex-ai/issues/30) | Implementation | [#10](https://github.com/himanshu231204/mutex-ai/issues/10) |
| [#31 Verify pinned A2A discovery before dispatch](https://github.com/himanshu231204/mutex-ai/issues/31) | Implementation | [#30](https://github.com/himanshu231204/mutex-ai/issues/30) |
| [#32 Authenticate A2A peers against the delegation graph](https://github.com/himanshu231204/mutex-ai/issues/32) | Implementation | [#30](https://github.com/himanshu231204/mutex-ai/issues/30) |
| [#33 Persist SendMessage admission and reject conflicting retries](https://github.com/himanshu231204/mutex-ai/issues/33) | Implementation | [#32](https://github.com/himanshu231204/mutex-ai/issues/32) |
| [#34 Expose guarded A2A SendMessage over HTTP+JSON](https://github.com/himanshu231204/mutex-ai/issues/34) | Implementation | [#13](https://github.com/himanshu231204/mutex-ai/issues/13), [#17](https://github.com/himanshu231204/mutex-ai/issues/17), [#21](https://github.com/himanshu231204/mutex-ai/issues/21), [#33](https://github.com/himanshu231204/mutex-ai/issues/33) |
| [#35 Implement a bounded A2A delegation client](https://github.com/himanshu231204/mutex-ai/issues/35) | Implementation | [#31](https://github.com/himanshu231204/mutex-ai/issues/31), [#32](https://github.com/himanshu231204/mutex-ai/issues/32) |
| [#36 Validate and persist structured A2A result artifacts](https://github.com/himanshu231204/mutex-ai/issues/36) | Implementation | [#13](https://github.com/himanshu231204/mutex-ai/issues/13), [#33](https://github.com/himanshu231204/mutex-ai/issues/33) |
| [#37 Recover unsent A2A jobs with a durable outbox dispatcher](https://github.com/himanshu231204/mutex-ai/issues/37) | Implementation | [#33](https://github.com/himanshu231204/mutex-ai/issues/33), [#35](https://github.com/himanshu231204/mutex-ai/issues/35) |
| [#38 Test SendMessage and cancellation racing across services](https://github.com/himanshu231204/mutex-ai/issues/38) | Verification | [#34](https://github.com/himanshu231204/mutex-ai/issues/34), [#35](https://github.com/himanshu231204/mutex-ai/issues/35), [#36](https://github.com/himanshu231204/mutex-ai/issues/36) |
| [#40 Run the A2A interoperability matrix across all role boundaries](https://github.com/himanshu231204/mutex-ai/issues/40) | Verification | [#34](https://github.com/himanshu231204/mutex-ai/issues/34), [#35](https://github.com/himanshu231204/mutex-ai/issues/35), [#36](https://github.com/himanshu231204/mutex-ai/issues/36), [#37](https://github.com/himanshu231204/mutex-ai/issues/37) |

## [M04 · LiteLLM model routing](https://github.com/himanshu231204/mutex-ai/milestone/4)

Switch offline backends by configuration and enforce model access and usage limits.

| Task | Work | Depends on |
| --- | --- | --- |
| [#39 Test alias coverage against the 17-role registry](https://github.com/himanshu231204/mutex-ai/issues/39) | Verification · Starter | — |
| [#41 Lock LiteLLM alongside Google ADK and A2A](https://github.com/himanshu231204/mutex-ai/issues/41) | Implementation | — |
| [#42 Bind approved logical aliases to ADK LiteLlm](https://github.com/himanshu231204/mutex-ai/issues/42) | Implementation | [#16](https://github.com/himanshu231204/mutex-ai/issues/16), [#39](https://github.com/himanshu231204/mutex-ai/issues/39), [#41](https://github.com/himanshu231204/mutex-ai/issues/41) |
| [#43 Filter deployment pools by tenant and data boundary](https://github.com/himanshu231204/mutex-ai/issues/43) | Implementation | [#39](https://github.com/himanshu231204/mutex-ai/issues/39) |
| [#44 Select healthy deployments with required capabilities](https://github.com/himanshu231204/mutex-ai/issues/44) | Implementation | [#43](https://github.com/himanshu231204/mutex-ai/issues/43) |
| [#45 Demonstrate switching between two offline model backends](https://github.com/himanshu231204/mutex-ai/issues/45) | Verification | [#42](https://github.com/himanshu231204/mutex-ai/issues/42), [#44](https://github.com/himanshu231204/mutex-ai/issues/44) |
| [#46 Charge inference usage to the task budget](https://github.com/himanshu231204/mutex-ai/issues/46) | Implementation | [#42](https://github.com/himanshu231204/mutex-ai/issues/42) |
| [#47 Bound model retries by policy and deadline](https://github.com/himanshu231204/mutex-ai/issues/47) | Implementation | [#44](https://github.com/himanshu231204/mutex-ai/issues/44), [#46](https://github.com/himanshu231204/mutex-ai/issues/46) |
| [#48 Emit privacy-preserving routing metrics](https://github.com/himanshu231204/mutex-ai/issues/48) | Implementation | [#47](https://github.com/himanshu231204/mutex-ai/issues/47) |
| [#49 Write a model deployment review checklist](https://github.com/himanshu231204/mutex-ai/issues/49) | Docs · Starter | — |

## [M05 · Identity investigation demo](https://github.com/himanshu231204/mutex-ai/milestone/5)

Run C0 → B0 → B1 from a clean checkout and recover its evidence after restart.

| Task | Work | Depends on |
| --- | --- | --- |
| [#50 Add a synthetic sign-in scenario catalog](https://github.com/himanshu231204/mutex-ai/issues/50) | Verification · Starter | — |
| [#51 Build the C0 investigation graph entry point](https://github.com/himanshu231204/mutex-ai/issues/51) | Implementation | [#15](https://github.com/himanshu231204/mutex-ai/issues/15), [#35](https://github.com/himanshu231204/mutex-ai/issues/35), [#36](https://github.com/himanshu231204/mutex-ai/issues/36) |
| [#52 Implement B0 identity selection and skipped gates](https://github.com/himanshu231204/mutex-ai/issues/52) | Implementation | [#35](https://github.com/himanshu231204/mutex-ai/issues/35), [#36](https://github.com/himanshu231204/mutex-ai/issues/36) |
| [#53 Run B1 against authorized sign-in evidence](https://github.com/himanshu231204/mutex-ai/issues/53) | Implementation | [#27](https://github.com/himanshu231204/mutex-ai/issues/27), [#42](https://github.com/himanshu231204/mutex-ai/issues/42), [#50](https://github.com/himanshu231204/mutex-ai/issues/50) |
| [#54 Propagate missing and stale sign-in evidence to C0](https://github.com/himanshu231204/mutex-ai/issues/54) | Implementation | [#51](https://github.com/himanshu231204/mutex-ai/issues/51), [#52](https://github.com/himanshu231204/mutex-ai/issues/52), [#53](https://github.com/himanshu231204/mutex-ai/issues/53) |
| [#55 Provide a one-command C0 to B0 to B1 demo](https://github.com/himanshu231204/mutex-ai/issues/55) | Implementation | [#45](https://github.com/himanshu231204/mutex-ai/issues/45), [#54](https://github.com/himanshu231204/mutex-ai/issues/54) |
| [#56 Recover the identity demo across process restart](https://github.com/himanshu231204/mutex-ai/issues/56) | Verification | [#29](https://github.com/himanshu231204/mutex-ai/issues/29), [#37](https://github.com/himanshu231204/mutex-ai/issues/37), [#55](https://github.com/himanshu231204/mutex-ai/issues/55) |
| [#57 Prove the identity demo stays read-only](https://github.com/himanshu231204/mutex-ai/issues/57) | Verification | [#55](https://github.com/himanshu231204/mutex-ai/issues/55) |
| [#58 Correlate the three identity workflow spans](https://github.com/himanshu231204/mutex-ai/issues/58) | Implementation | [#55](https://github.com/himanshu231204/mutex-ai/issues/55) |
| [#60 Publish a first investigation walkthrough](https://github.com/himanshu231204/mutex-ai/issues/60) | Docs | [#56](https://github.com/himanshu231204/mutex-ai/issues/56), [#57](https://github.com/himanshu231204/mutex-ai/issues/57), [#58](https://github.com/himanshu231204/mutex-ai/issues/58) |

## [M06 · Coverage and Blue Team](https://github.com/himanshu231204/mutex-ai/milestone/6)

Qualify read-only sources and combine B1–B4 observations into a bounded B5 proposal.

| Task | Work | Depends on |
| --- | --- | --- |
| [#59 Prepare the read-only source qualification record](https://github.com/himanshu231204/mutex-ai/issues/59) | Docs · Starter | — |
| [#61 Schedule scoped connector polling and heartbeat checks](https://github.com/himanshu231204/mutex-ai/issues/61) | Implementation | [#26](https://github.com/himanshu231204/mutex-ai/issues/26) |
| [#62 Expose a tenant-scoped coverage summary](https://github.com/himanshu231204/mutex-ai/issues/62) | Implementation | [#61](https://github.com/himanshu231204/mutex-ai/issues/61) |
| [#63 Implement B2 workload observation handling](https://github.com/himanshu231204/mutex-ai/issues/63) | Implementation | [#27](https://github.com/himanshu231204/mutex-ai/issues/27), [#42](https://github.com/himanshu231204/mutex-ai/issues/42) |
| [#64 Implement B3 service and traffic observations](https://github.com/himanshu231204/mutex-ai/issues/64) | Implementation | [#27](https://github.com/himanshu231204/mutex-ai/issues/27), [#42](https://github.com/himanshu231204/mutex-ai/issues/42) |
| [#65 Implement B4 review of imported cloud findings](https://github.com/himanshu231204/mutex-ai/issues/65) | Implementation | [#27](https://github.com/himanshu231204/mutex-ai/issues/27), [#42](https://github.com/himanshu231204/mutex-ai/issues/42) |
| [#69 Dispatch eligible B0 branches concurrently](https://github.com/himanshu231204/mutex-ai/issues/69) | Implementation | [#52](https://github.com/himanshu231204/mutex-ai/issues/52), [#63](https://github.com/himanshu231204/mutex-ai/issues/63), [#64](https://github.com/himanshu231204/mutex-ai/issues/64), [#65](https://github.com/himanshu231204/mutex-ai/issues/65) |
| [#71 Join Blue observations by role and revision](https://github.com/himanshu231204/mutex-ai/issues/71) | Implementation | [#69](https://github.com/himanshu231204/mutex-ai/issues/69) |
| [#73 Gate B5 on fresh evidence and approved playbooks](https://github.com/himanshu231204/mutex-ai/issues/73) | Implementation | [#71](https://github.com/himanshu231204/mutex-ai/issues/71) |
| [#75 Validate the Blue investigation matrix end to end](https://github.com/himanshu231204/mutex-ai/issues/75) | Verification | [#62](https://github.com/himanshu231204/mutex-ai/issues/62), [#73](https://github.com/himanshu231204/mutex-ai/issues/73) |

## [M07 · Purple Team review and verification](https://github.com/himanshu231204/mutex-ai/milestone/7)

Review evidence and proposed changes, verify outcomes and prepare quarantined regressions.

| Task | Work | Depends on |
| --- | --- | --- |
| [#66 Create reviewed package applicability examples](https://github.com/himanshu231204/mutex-ai/issues/66) | Verification · Starter | — |
| [#67 Route Purple lifecycle events through C0 and P0](https://github.com/himanshu231204/mutex-ai/issues/67) | Implementation | [#51](https://github.com/himanshu231204/mutex-ai/issues/51) |
| [#68 Implement P1 evidence and ownership review](https://github.com/himanshu231204/mutex-ai/issues/68) | Implementation | [#66](https://github.com/himanshu231204/mutex-ai/issues/66), [#67](https://github.com/himanshu231204/mutex-ai/issues/67), [#42](https://github.com/himanshu231204/mutex-ai/issues/42) |
| [#70 Produce reversible P2 remediation proposals](https://github.com/himanshu231204/mutex-ai/issues/70) | Implementation | [#68](https://github.com/himanshu231204/mutex-ai/issues/68) |
| [#72 Bind review records to an immutable proposal revision](https://github.com/himanshu231204/mutex-ai/issues/72) | Implementation | [#70](https://github.com/himanshu231204/mutex-ai/issues/70) |
| [#74 Start independent P3 verification from trusted receipts](https://github.com/himanshu231204/mutex-ai/issues/74) | Implementation | [#67](https://github.com/himanshu231204/mutex-ai/issues/67) |
| [#76 Evaluate P3 health and deployment evidence per instance](https://github.com/himanshu231204/mutex-ai/issues/76) | Implementation | [#74](https://github.com/himanshu231204/mutex-ai/issues/74) |
| [#77 Stage redacted P4 drafts in quarantine](https://github.com/himanshu231204/mutex-ai/issues/77) | Implementation | [#67](https://github.com/himanshu231204/mutex-ai/issues/67) |
| [#78 Draft P5 regression recommendations from reviewed verdicts](https://github.com/himanshu231204/mutex-ai/issues/78) | Implementation | [#67](https://github.com/himanshu231204/mutex-ai/issues/67), [#42](https://github.com/himanshu231204/mutex-ai/issues/42) |
| [#79 Exercise the full Purple review and verification lifecycle](https://github.com/himanshu231204/mutex-ai/issues/79) | Verification | [#72](https://github.com/himanshu231204/mutex-ai/issues/72), [#76](https://github.com/himanshu231204/mutex-ai/issues/76) |

## [M08 · Isolated Red Team evaluation](https://github.com/himanshu231204/mutex-ai/milestone/8)

Replay approved synthetic fixtures in an isolated lab and return sanitized verdicts.

| Task | Work | Depends on |
| --- | --- | --- |
| [#80 Document the lab fixture review rubric](https://github.com/himanshu231204/mutex-ai/issues/80) | Docs · Starter | — |
| [#81 Validate reviewed fixture manifests at lab intake](https://github.com/himanshu231204/mutex-ai/issues/81) | Implementation | [#77](https://github.com/himanshu231204/mutex-ai/issues/77) |
| [#82 Build the isolated R0 evaluation graph](https://github.com/himanshu231204/mutex-ai/issues/82) | Implementation | [#35](https://github.com/himanshu231204/mutex-ai/issues/35), [#36](https://github.com/himanshu231204/mutex-ai/issues/36), [#81](https://github.com/himanshu231204/mutex-ai/issues/81) |
| [#83 Connect R1 to the deterministic mock runner](https://github.com/himanshu231204/mutex-ai/issues/83) | Implementation | [#81](https://github.com/himanshu231204/mutex-ai/issues/81) |
| [#84 Score policy assertions deterministically in R2](https://github.com/himanshu231204/mutex-ai/issues/84) | Implementation | [#83](https://github.com/himanshu231204/mutex-ai/issues/83) |
| [#85 Grade synthetic outcomes with the R3 rubric](https://github.com/himanshu231204/mutex-ai/issues/85) | Implementation | [#42](https://github.com/himanshu231204/mutex-ai/issues/42), [#83](https://github.com/himanshu231204/mutex-ai/issues/83) |
| [#86 Join lab verdicts with policy failure precedence](https://github.com/himanshu231204/mutex-ai/issues/86) | Implementation | [#82](https://github.com/himanshu231204/mutex-ai/issues/82), [#84](https://github.com/himanshu231204/mutex-ai/issues/84), [#85](https://github.com/himanshu231204/mutex-ai/issues/85) |
| [#88 Verify lab isolation under default configuration](https://github.com/himanshu231204/mutex-ai/issues/88) | Verification | [#82](https://github.com/himanshu231204/mutex-ai/issues/82) |
| [#90 Add untrusted-content regression controls to lab suites](https://github.com/himanshu231204/mutex-ai/issues/90) | Verification | [#86](https://github.com/himanshu231204/mutex-ai/issues/86) |
| [#92 Return reviewed lab verdicts through the broker](https://github.com/himanshu231204/mutex-ai/issues/92) | Implementation | [#78](https://github.com/himanshu231204/mutex-ai/issues/78), [#86](https://github.com/himanshu231204/mutex-ai/issues/86) |

## [M09 · Decision quality and evaluation](https://github.com/himanshu231204/mutex-ai/milestone/9)

Evaluate deterministic decisions and compare optional challengers with reviewed, reproducible evidence.

| Task | Work | Depends on |
| --- | --- | --- |
| [#87 Curate synthetic disposition examples for the reducer](https://github.com/himanshu231204/mutex-ai/issues/87) | Verification · Starter | — |
| [#89 Compute C0 advisory dispositions with deterministic rules](https://github.com/himanshu231204/mutex-ai/issues/89) | Implementation | [#54](https://github.com/himanshu231204/mutex-ai/issues/54), [#87](https://github.com/himanshu231204/mutex-ai/issues/87) |
| [#91 Track evidence requests and escalate expired reviews](https://github.com/himanshu231204/mutex-ai/issues/91) | Implementation | [#89](https://github.com/himanshu231204/mutex-ai/issues/89) |
| [#93 Version evaluation datasets and prevent incident leakage](https://github.com/himanshu231204/mutex-ai/issues/93) | Implementation | [#87](https://github.com/himanshu231204/mutex-ai/issues/87) |
| [#94 Run Google ADK Eval on curated local trajectories](https://github.com/himanshu231204/mutex-ai/issues/94) | Verification | [#53](https://github.com/himanshu231204/mutex-ai/issues/53), [#93](https://github.com/himanshu231204/mutex-ai/issues/93) |
| [#95 Add an optional TypeSafe Jev shadow adapter](https://github.com/himanshu231204/mutex-ai/issues/95) | Implementation | [#89](https://github.com/himanshu231204/mutex-ai/issues/89), [#93](https://github.com/himanshu231204/mutex-ai/issues/93) |
| [#96 Export sanitized paired experiments to self-hosted Langfuse](https://github.com/himanshu231204/mutex-ai/issues/96) | Implementation | [#58](https://github.com/himanshu231204/mutex-ai/issues/58), [#93](https://github.com/himanshu231204/mutex-ai/issues/93) |
| [#97 Report incident-level evaluation metrics and uncertainty](https://github.com/himanshu231204/mutex-ai/issues/97) | Implementation | [#93](https://github.com/himanshu231204/mutex-ai/issues/93) |
| [#98 Require review for durable agent memory promotion](https://github.com/himanshu231204/mutex-ai/issues/98) | Implementation | [#27](https://github.com/himanshu231204/mutex-ai/issues/27) |
| [#99 Rehearse candidate promotion and manifest rollback](https://github.com/himanshu231204/mutex-ai/issues/99) | Verification | [#94](https://github.com/himanshu231204/mutex-ai/issues/94), [#97](https://github.com/himanshu231204/mutex-ai/issues/97) |

## [M10 · Reliability and release readiness](https://github.com/himanshu231204/mutex-ai/milestone/10)

Document and verify isolation, recovery, operability and read-only release gates.

| Task | Work | Depends on |
| --- | --- | --- |
| [#100 Create a release evidence template](https://github.com/himanshu231204/mutex-ai/issues/100) | Docs · Starter | — |
| [#101 Check every role and tool permission in CI](https://github.com/himanshu231204/mutex-ai/issues/101) | Verification | [#14](https://github.com/himanshu231204/mutex-ai/issues/14) |
| [#102 Rehearse emergency revocation during an active workflow](https://github.com/himanshu231204/mutex-ai/issues/102) | Verification | [#38](https://github.com/himanshu231204/mutex-ai/issues/38) |
| [#103 Qualify worker loss on two independent hosts](https://github.com/himanshu231204/mutex-ai/issues/103) | Verification | [#37](https://github.com/himanshu231204/mutex-ai/issues/37) |
| [#104 Test lease fencing during a network partition](https://github.com/himanshu231204/mutex-ai/issues/104) | Verification | [#37](https://github.com/himanshu231204/mutex-ai/issues/37) |
| [#105 Qualify PostgreSQL primary promotion during recovery](https://github.com/himanshu231204/mutex-ai/issues/105) | Verification | [#37](https://github.com/himanshu231204/mutex-ai/issues/37) |
| [#106 Rehearse A2A peer identity rotation](https://github.com/himanshu231204/mutex-ai/issues/106) | Verification | [#34](https://github.com/himanshu231204/mutex-ai/issues/34), [#35](https://github.com/himanshu231204/mutex-ai/issues/35) |
| [#107 Benchmark investigation latency and saturation](https://github.com/himanshu231204/mutex-ai/issues/107) | Verification | [#55](https://github.com/himanshu231204/mutex-ai/issues/55), [#58](https://github.com/himanshu231204/mutex-ai/issues/58) |
| [#108 Surface actionable workflow health alerts](https://github.com/himanshu231204/mutex-ai/issues/108) | Implementation | [#58](https://github.com/himanshu231204/mutex-ai/issues/58), [#62](https://github.com/himanshu231204/mutex-ai/issues/62) |
| [#109 Assemble the read-only release qualification report](https://github.com/himanshu231204/mutex-ai/issues/109) | Docs | [#40](https://github.com/himanshu231204/mutex-ai/issues/40), [#60](https://github.com/himanshu231204/mutex-ai/issues/60), [#75](https://github.com/himanshu231204/mutex-ai/issues/75), [#79](https://github.com/himanshu231204/mutex-ai/issues/79), [#88](https://github.com/himanshu231204/mutex-ai/issues/88), [#92](https://github.com/himanshu231204/mutex-ai/issues/92), [#99](https://github.com/himanshu231204/mutex-ai/issues/99), [#100](https://github.com/himanshu231204/mutex-ai/issues/100), [#101](https://github.com/himanshu231204/mutex-ai/issues/101), [#102](https://github.com/himanshu231204/mutex-ai/issues/102), [#103](https://github.com/himanshu231204/mutex-ai/issues/103), [#104](https://github.com/himanshu231204/mutex-ai/issues/104), [#105](https://github.com/himanshu231204/mutex-ai/issues/105), [#106](https://github.com/himanshu231204/mutex-ai/issues/106), [#107](https://github.com/himanshu231204/mutex-ai/issues/107), [#108](https://github.com/himanshu231204/mutex-ai/issues/108) |

## [M11 · Integration platform](https://github.com/himanshu231204/mutex-ai/milestone/11)

Connect one read-only identity source through a public API, then qualify further integrations separately. Tasks marked "Design first" need an approved contract before implementation.

| Task | Work | Depends on |
| --- | --- | --- |
| [#133 Run the case service and C0 worker on a schedule](https://github.com/himanshu231204/mutex-ai/issues/133) | Implementation | [#34](https://github.com/himanshu231204/mutex-ai/issues/34) |
| [#134 Define the v1 public API contracts and principal context (IP01)](https://github.com/himanshu231204/mutex-ai/issues/134) | Implementation | — |
| [#135 Add the integration registry with reviewed revisions (IP02)](https://github.com/himanshu231204/mutex-ai/issues/135) | Implementation | [#134](https://github.com/himanshu231204/mutex-ai/issues/134) |
| [#136 Commit intake receipts under the tenant lock (IP03)](https://github.com/himanshu231204/mutex-ai/issues/136) | Implementation | [#61](https://github.com/himanshu231204/mutex-ai/issues/61), [#62](https://github.com/himanshu231204/mutex-ai/issues/62), [#135](https://github.com/himanshu231204/mutex-ai/issues/135) |
| [#137 Publish a thin Python client and CLI for the v1 routes (IP04)](https://github.com/himanshu231204/mutex-ai/issues/137) | Implementation | [#136](https://github.com/himanshu231204/mutex-ai/issues/136) |
| [#138 Accept on-demand identity investigation requests (IP05)](https://github.com/himanshu231204/mutex-ai/issues/138) | Implementation | [#55](https://github.com/himanshu231204/mutex-ai/issues/55), [#56](https://github.com/himanshu231204/mutex-ai/issues/56), [#57](https://github.com/himanshu231204/mutex-ai/issues/57), [#133](https://github.com/himanshu231204/mutex-ai/issues/133), [#136](https://github.com/himanshu231204/mutex-ai/issues/136), [#137](https://github.com/himanshu231204/mutex-ai/issues/137) |
| [#139 Add signed webhooks and reviewed notifications (IP06)](https://github.com/himanshu231204/mutex-ai/issues/139) | Implementation · Design first | [#138](https://github.com/himanshu231204/mutex-ai/issues/138) |
| [#140 Add read-only provider adapters one at a time (IP07)](https://github.com/himanshu231204/mutex-ai/issues/140) | Implementation · Design first | [#63](https://github.com/himanshu231204/mutex-ai/issues/63), [#64](https://github.com/himanshu231204/mutex-ai/issues/64), [#65](https://github.com/himanshu231204/mutex-ai/issues/65), [#136](https://github.com/himanshu231204/mutex-ai/issues/136) |
| [#141 Import scanner findings and export reviewed reports (IP08)](https://github.com/himanshu231204/mutex-ai/issues/141) | Implementation · Design first | [#79](https://github.com/himanshu231204/mutex-ai/issues/79), [#139](https://github.com/himanshu231204/mutex-ai/issues/139) |
| [#142 Expose restricted external A2A and MCP facades (IP09)](https://github.com/himanshu231204/mutex-ai/issues/142) | Implementation · Design first | [#40](https://github.com/himanshu231204/mutex-ai/issues/40), [#138](https://github.com/himanshu231204/mutex-ai/issues/138) |
| [#143 Package the integration services for Compose and Helm (IP10)](https://github.com/himanshu231204/mutex-ai/issues/143) | Implementation · Design first | [#139](https://github.com/himanshu231204/mutex-ai/issues/139) |
