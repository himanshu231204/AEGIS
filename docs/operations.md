# Response and remediation

[Architecture](architecture.md) · [Roadmap](roadmap.md)

## Example incident — login failures spike

Suppose a login API normally receives 100 requests per minute and suddenly receives 15,000. These figures illustrate a case, not a universal threshold. A client retry bug could look similar to an attack.

1. **Protect availability.** The existing gateway applies its configured rate limits immediately. Record the rule ID, affected route, response codes and service health.
2. **Investigate.** Correlate authentication outcomes, successful session creation, recent releases and gateway events over the same time window. Preserve redacted evidence before changes. Check whether a shared proxy explains the traffic.
3. **Decide.** If evidence is incomplete, notify the operator and keep collecting. If a release triggered retries, route to the service owner. If evidence supports account compromise, request revocation of the affected session and require reauthentication.
4. **Contain.** Bind the request to a tenant, resource, permitted action and evidence. Check live state again before execution. A broad account lockout requires review.
5. **Verify.** Compare legitimate sign-in success, error rates and latency with baseline. Confirm revoked sessions remain invalid. Remove temporary restrictions on expiry or earlier if they disrupt legitimate traffic. Escalate if activity persists.
6. **Learn.** Record the timeline, decision, affected users and recovery evidence. Submit any proposed rule changes for review and replay against both genuine incidents and benign traffic.

## Decision policy

The initial deployment is read-only. The following policy describes later phases.

| Action | Authority | Failure handling |
| --- | --- | --- |
| Correlate authorized events and draft a case | Automatic | Mark gaps and request review |
| Apply existing local controls | Existing security product | Monitor errors independently of ADK |
| Temporarily restrict traffic on one route | Explicit preauthorization with scope, expiry and impact limits | Expire automatically and restore the prior rule |
| Revoke a session or isolate a noncritical host | Approved playbook with corroborating evidence | Require fresh sign-in or reviewed reconnection |
| Change production code, privileged identities or critical infrastructure | Human approval tied to the exact change | Stop rollout and follow the recovery plan |
| Expand scope, disable auditing or act against third parties | Denied | Record and escalate |

The policy service checks authenticated identity, tenant, resource ownership, action arguments, evidence freshness and approval expiry. Changes to the target or arguments invalidate approval. Use an idempotency key per action and reconcile uncertain outcomes before retrying. A kill switch stops new automated changes while monitoring continues.

ADK callbacks can reject a request early. The executor independently enforces authorization even if a callback is skipped. Log the policy version, decision, approver, before and after state, and verification result without storing secrets.

## Example finding — vulnerable dependency

1. Link the advisory to the affected build and deployed artifact. Keep applicability unconfirmed when only repository evidence exists.
2. Prioritize by vendor severity, service exposure, business criticality and compensating controls. Assign an owner.
3. Prepare a pull request with the vendor-supported update, test plan and prior artifact identifier.
4. Run regression and health checks in staging. Require approval for the exact production artifact.
5. Roll out gradually. On degradation, stop, restore the approved prior state where safe and keep the finding open. Escalate if rollback would restore unacceptable risk.
6. Confirm the updated artifact is running, the source has refreshed and health checks pass. A merged pull request or missing alert alone cannot close the case.
