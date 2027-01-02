# Project governance

Contributors coordinate in [the backlog](contributor-backlog.md), follow the [code of conduct](../CODE_OF_CONDUCT.md) and submit focused changes through the [contribution guide](../CONTRIBUTING.md). Comment before starting shared work and link the pull request to its task. Do not claim completion without evidence.

## Review responsibilities

| Role | Responsibility |
| --- | --- |
| Contributor | Explain scope, design impact, tests, skipped checks and rollback |
| [Code owner](../.github/CODEOWNERS) | Route review, verify compatibility and record the merge decision |
| Security or privacy reviewer | Independently review changed grants, trust boundaries, data flows and credential handling |
| Release lead | Assemble evidence, verify artifact identity and record a release decision |
| Service owner | Authorize deployment scope, contacts, objectives and recovery plan |

A maintainer can coordinate multiple roles. Changes affecting trust and deployment require an independent reviewer. If none is available, hold the decision. Report sensitive issues under the [security policy](../SECURITY.md).

## Decision and repository controls

Discuss substantial changes in an issue. Document alternatives, trade-offs and affected contracts in the [decision log](decisions.md). Resolve objections with evidence and record unresolved concerns. If consensus fails, the code owner records a decision or defers the change. Escalate conduct concerns through the code of conduct.

Maintainers should protect main against direct pushes, force updates and deletion, require the verify job and independent review, dismiss stale approvals and review access regularly. Verify these settings in GitHub before release. This document does not configure branch protection. Keep privileged release credentials separate from pull request workflows.
