# From a security finding to a verified fix

[High-level design](high-level-design.md) · [Operations](operations.md) · [Decisions](decisions.md)

**Proposed integrations.** mutex-ai currently has no connected sensors or deployment credentials. Start with one source for a service you own. The first release would only read evidence and prepare a case.

## Which tool answers which question?

| Question | Candidate tool or record | What the analyst needs |
| --- | --- | --- |
| What is installed on an enrolled host? | Wazuh endpoint inventory and vendor security advisories | OS release, full package build, host ID and observation time |
| What dependency does the repository declare? | GitHub Dependabot alerts and lockfile | Repository, branch, dependency path and advisory |
| Which revision actually serves traffic? | CI build record, container registry and deployment inventory | Commit → artifact digest → running replicas |
| Is a cloud or identity alert related? | Provider findings, identity logs and asset register | Matching tenant, resource, time window and owner |
| Is the service healthy? | Application tests, traces and service metrics | Baseline and post-change results for critical user flows |
| Who coordinates the case? | Google ADK workers and PostgreSQL case service | Evidence links, missing facts, owner and recommended next step |
| Who applies the fix? | Reviewed CI/CD pipeline or managed OS patch service | Approved target, release ID, rollout plan and recovery procedure |

Use [the coverage matrix](architecture.md) for Windows, cloud, Kubernetes and enterprise alternatives. Tool availability and coverage depend on supported platforms and enabled features. The ADK worker has no production write credential.

## Example 1 — Is an older package actually vulnerable?

A host product reports a package associated with a published advisory. The engineer checks the exact OS distribution, release and package revision against the vendor's advisory. A vendor can apply a security fix while keeping the older upstream version number. This is called backporting.

- **Already fixed by the vendor build.** Attach the advisory and fresh package evidence. Record why the finding does not apply to this host. Avoid suppressing it across the fleet.
- **Affected and a fix exists.** The service owner tests the vendor update on a representative workload. After approval the patch service rolls out in stages. Follow vendor guidance for restart or reboot requirements. Verify the active version and service health after the change.
- **Insufficient evidence or no patch.** Keep the case open. Assign an owner and review date. Document any approved temporary protection and remaining risk.

## Example 2 — The pull request merged but production is still affected

A Dependabot alert identifies a dependency in a lockfile. When enabled and a compatible update is available, Dependabot security updates can propose a pull request. The engineer reviews the dependency change and runs the affected application tests. The release pipeline builds a replacement artifact.

Suppose the old image is A and the approved replacement is B. Deployment inventory shows two replicas on B and one still on A. The case remains open even if GitHub has closed its alert. Confirm each in-scope replica runs an approved build with the corrected dependency, check fresh source evidence and verify the service still works. If rollout fails, stop and follow the [recovery policy](operations.md).

## Minimum evidence for closure

Record the affected asset and owner, original evidence, applicability decision, approved change or documented exception, fresh verification timestamp, deployed build and health result where applicable. Distinguish fixed, not affected and accepted risk. A missing signal, stale inventory or successful CI job alone cannot prove remediation.

## References

- [Wazuh inventory and vulnerability detection](https://documentation.wazuh.com/current/user-manual/capabilities/vulnerability-detection/how-it-works.html)
- [GitHub Dependabot security updates](https://docs.github.com/en/code-security/dependabot/dependabot-security-updates/about-dependabot-security-updates)
- [Red Hat on backported fixes and version-only false positives](https://access.redhat.com/security/updates/backporting)
