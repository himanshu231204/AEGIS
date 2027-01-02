## Purpose

Link the issue and explain the behavior change.

## Verification

List commands, results and any checks skipped. Use synthetic examples only.

For documentation changes include `make docs` results. Identify any release gates affected and distinguish verified behavior from planned capabilities.

## Risk and recovery

Describe authorization, data handling, compatibility, migrations and rollback where relevant.

- [ ] I reviewed the changes for credentials and private evidence.
- [ ] I added or updated tests and documentation where applicable.
- [ ] I added a changelog entry, `changelog.d/<short-name>.<type>.md`, ending with my GitHub username. CI fails without it.
- [ ] I verified that role permissions and deployment boundaries remain intentional.
