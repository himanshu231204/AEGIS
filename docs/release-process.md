# Release process

Only developer previews are published. There is no supported production release. A milestone, successful build or package version does not establish production support. See the [changelog](../CHANGELOG.md) and [security policy](../SECURITY.md). For versioning rules and the commands to run, use [RELEASE.md](../RELEASE.md).

## Candidate procedure

1. The release lead selects a reviewed commit and records the intended scope, support window and previous verified revision. Choose the version with the [versioning rules](../RELEASE.md#versioning-rules). Document breaking changes even before 1.0.
2. Review ADK and A2A compatibility, contract diffs, client upgrade order, database compatibility and rollback limits. Check that the [changelog entries](../changelog.d/README.md) cover every operator-visible change.
3. From a clean checkout execute the [test matrix](testing-strategy.md). Attach CI run, commit, dependency lock digest, migration ledger, sanitized results and any skipped tests.
4. Build immutable artifacts once. Produce a [dependency inventory](dependency-security.md), provenance and signatures. A second reviewer verifies the digest and signer independently. The release workflow builds the package and attaches PyPI attestations. The dependency inventory and independent verification remain manual.
5. Record each [release gate](production-readiness.md). Require a separate reviewer and service owner before approving a pilot. Never promote on incomplete evidence.

## First developer preview

Version `0.1.0a1` was published to [PyPI](https://pypi.org/project/mutex-ai/0.1.0a1/) and [GitHub](https://github.com/himanshu231204/mutex-ai/releases/tag/v0.1.0a1) on 2027-01-02. Its scope is experimental library functionality and offline checks. Full agent workflows, live provider integrations and production qualification remain open. Refer to the [release notes](../CHANGELOG.md) for the breaking naming, schema and contract changes from the development snapshots.

Users can install the exact preview in a fresh Python 3.12 environment.

```sh
uv venv --python 3.12
uv pip install mutex-ai==0.1.0a1
uv run --no-project python -m mutex_ai check
```

The check validates offline configuration and versions. It does not launch a production service.

## Publish to PyPI

`make package` builds the source archive and wheel, installs the wheel in a clean environment and tests it outside the checkout. CI runs it on every pull request.

The [release workflow](../.github/workflows/release.yml) uses PyPI trusted publishing, so no token is stored. PyPI accepts uploads only from this repository and the filename `release.yml`. To publish, an authorized maintainer:

1. Creates a `release/` branch, sets the version in pyproject.toml and runs `uv lock`. A version can never be uploaded twice.
2. Runs `uv run --locked towncrier build --yes --version VERSION`. This moves the entries from `changelog.d` into a dated section of CHANGELOG.md and deletes the entry files. Skip this step for a `.dev` snapshot, so the entries stay pending for the first real release.
3. Reviews the new section, adds a short summary if users must act, and merges the `release/VERSION` branch with passing CI. This is the decision to release.
4. Approves the upload when the release workflow pauses for the `pypi` environment.

After the merge, the [tag workflow](../.github/workflows/tag-release.yml) checks that the branch name matches the version, creates the tag `v` followed by that version with the changelog section as its message, and starts the release workflow. It ignores forks and never moves an existing tag.

The workflow rejects a tag that differs from the version or a commit that is not on main. It runs every CI job, including the database tests, before it uploads. After the upload it creates a GitHub Release with the changelog section, the same files and their SHA-256 checksums. Add required reviewers to the `pypi` GitHub environment to approve each upload.

A `.dev` version is a snapshot for packaging and evaluation. Publishing one passes no [release gate](production-readiness.md) and supports no deployment.

## Publish and withdraw

Only an authorized maintainer may tag the reviewed revision and publish matching artifacts, checksums, support dates, upgrade instructions, known limitations and rollback steps. Never move a published tag. Verify the downloaded artifact against the reviewed digest before rollout.

For a defect, pause distribution, mark the affected versions, notify operators and revert to a verified compatible artifact. Use [recovery](disaster-recovery.md) when schema compatibility prevents rollback. Record the action and publish a new version after regression testing. Sensitive reports follow private disclosure.
