---
name: database-change
description: >-
  Add or modify PostgreSQL persistence, ADK session storage or migrations with tenant isolation and safe verification.
---

# Change the database

1. Read docs/database.md, docs/erd.md, docs/context-memory.md and db migrations. Check the migration plan in mutex_ai/migrations.py.
2. Append migrations instead of editing applied migrations. Update the ordered migration plan and packaged runtime data if necessary.
3. Preserve zone separation, tenant scopes, row-level security, transaction boundaries and audit records. Use the existing ADK session persistence interface where appropriate.
4. Use synthetic test data. Exercise both database profiles, fresh migrations, repeated migration application and the documented recovery process. Do not use production DSNs or reset operational databases.
5. Document schema and recovery changes. Run make check; run make integration only when MUTEX_AI_TEST_ADMIN_DSN points at a verified disposable cluster. Explicitly report missing infrastructure.
