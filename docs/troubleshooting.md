# Troubleshooting

Use these checks in a local checkout. Do not paste credentials or unredacted logs in a public issue.

| Symptom | Inspect | Safe resolution |
| --- | --- | --- |
| Dependency lock fails | `uv lock --check` and changes in pyproject.toml | Restore matching reviewed files or update the lock deliberately and rerun `make sync smoke` |
| Configuration rejected | Compare variable names and profile with [settings](configuration-reference.md) | Remove external bindings from offline configuration and rerun `uv run --locked python -m mutex_ai check` |
| Database startup fails | `docker compose ps` and loopback ports 55431 and 55432 | Resolve the local port conflict and rerun `make up`. Never redirect to a serving cluster |
| Authentication fails after restart | Check for original .mutex-ai password files without printing them | Restore the matching local secrets. Recreating passwords does not change initialized volumes |
| Migration mismatch | `make status` and committed migration history | Stop on checksum drift. Restore original files and review a forward migration. Never edit the ledger manually |
| Contract diff | `git diff -- mutex_ai/contracts/generated` | Review intentional schema changes with the source and regenerate via `make contracts` |
| Link check fails | `make docs` and reported file and line | Check filename case, tracked target and heading. Stage new targets with Git |
| Tests skip database work | Check whether a disposable cluster was provisioned | Use CI or the isolated [integration setup](development.md). Do not use a development volume |
| Coverage remains stale | Verify owner, source sequence and last valid heartbeat | Investigate the exporter and wait for a validated fresh heartbeat. Keep the assessment incomplete |

If blocked, record the revision, platform, failing command, sanitized error category and minimal synthetic reproduction. Use [support](../.github/SUPPORT.md) for routine issues and [private disclosure](../SECURITY.md) for sensitive ones.
