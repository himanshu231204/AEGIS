---
name: verify-change
description: >-
  Run the repository's verification commands and report actual results, including failures or skipped integration checks.
---

# Verify a change

1. Check the working tree and locked Python 3.12 environment. Run make sync if dependencies are missing.
2. Stage only the intended new documentation/configuration paths for handbook discovery with maintainer authorization. Run make agent-config, make docs, make check and make smoke.
3. Run uv run --locked pre-commit run --all-files and inspect generated contract differences. Run make package for packaging or release-related changes.
4. Run make integration only with MUTEX_AI_TEST_ADMIN_DSN verified to reference a disposable PostgreSQL cluster. Do not create or alter operational infrastructure. A skipped integration test is not a pass.
5. Report each command and result, failed or skipped checks and why, and whether the change meets its acceptance criteria. Do not suppress failing checks or loosen policies.
