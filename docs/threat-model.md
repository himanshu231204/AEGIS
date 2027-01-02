# Threat model

Protect tenant evidence, workload credentials, grants, case history, model inputs and the integrity of approvals. Assume externally supplied records, retrieved text, model output and peer messages can be misleading. Trust is limited to a validated identity for one operation. A compromised worker remains in scope.

## Boundary review

| Crossing and risk | Required control | Negative test and expected evidence |
| --- | --- | --- |
| Exporter to collector, replay or forgery | Verify signature, sequence, source ownership and freshness | Resubmit a synthetic batch and observe one event. An altered batch fails closed |
| Evidence to model, untrusted instructions | Separate data from role instructions, minimize context and enforce grants outside ADK | Synthetic canary text cannot select a new tool, model or destination |
| Coordinator to peer, impersonation | Validate pinned card, peer identity, audience, grant, revision and allowed graph edge | Wrong audience or zone yields no child task |
| Worker to MCP, stale authority | Recheck budget, revocation and lease at commit, retain a unique receipt | Pause a disposable worker and resume after takeover. Only the current generation may commit |
| Session to memory, tenant leakage | Scope by tenant, role and revision. Review promotion and expiry | A different tenant receives neither content nor existence details |
| Operations to lab, sensitive export | Separate stores and identities. Accept only reviewed synthetic packages through a broker | Extra fields or altered digest prevent import and generate a denial |
| Gateway to provider, unintended disclosure | Apply [routing constraints](model-routing.md) on every attempt | No eligible deployment means zero calls and an incomplete assessment |
| Build to deployment, dependency substitution | Review pins, verify provenance and deploy by digest | An unrecognized artifact is refused before startup |

## Review procedure

For every new tool, provider, role or data class, draw its incoming and outgoing edges in the [design](high-level-design.md). Identify the principal, asset owner, failure behavior and independent enforcement point. Attach a synthetic denial test and a positive control. Record remaining risk, accountable owner, mitigation deadline and review date in the release evidence.

Local tests cannot qualify a real identity provider, broker, storage policy or network boundary. Security reviewers must independently verify those controls before [G2 and G4](production-readiness.md#release-gates). Report sensitive findings through the [security policy](../SECURITY.md).
