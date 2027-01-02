---
name: prepare-release
description: >-
  Prepare and verify an explicitly requested release without creating tags or publishing artifacts.
---

# Prepare a release

1. Read docs/release-process.md, docs/dependency-security.md and docs/production-readiness.md. Confirm the maintainer-approved version and scope; do not infer publish permission from a preparation request.
2. Review release blockers, version metadata and lockfile consistency, and changelog fragments. Follow the documented towncrier procedure for reviewed release notes.
3. Run make check, make smoke, make package and the required integration and audit gates. Use a disposable database. Do not bypass failures or claim skipped checks are passed.
4. Inspect the built package contents, installation check, version and dependency metadata. Document any limitations, unresolved gates and Trusted Publishing prerequisites.
5. Return the candidate version, evidence and next steps. Creating a tag, merging a release/ pull request (which creates the tag and starts publishing), pushing a release and uploading to PyPI require separate explicit authorization.
