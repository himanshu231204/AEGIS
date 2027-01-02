# Releasing mutex-ai

This page has the versioning rules and the steps to publish the `mutex-ai` package. The [release process](docs/release-process.md) covers evidence, approvals and withdrawal in detail. A published version is not approval for production use. That needs every [release gate](docs/production-readiness.md).

## What a release contains

| Item | Where |
| --- | --- |
| Package | `mutex-ai` on PyPI, imported as `mutex_ai`. Python 3.12 only |
| Files | One wheel, one source archive and `SHA256SUMS` |
| Notes | A dated section in [CHANGELOG.md](CHANGELOG.md) and a GitHub Release |
| Tag | `v` followed by the exact version, such as `v0.1.0a1`, with the release notes as its message |

## Versioning rules

Versions are `MAJOR.MINOR.PATCH`, following [Semantic Versioning](https://semver.org/) and written in the [Python version format](https://packaging.python.org/en/latest/specifications/version-specifiers/).

### Choose the number

Use the highest row that applies to any change in the release.

| Change | Before 1.0 | From 1.0 |
| --- | --- | --- |
| Breaking: users must change code, settings, databases, tokens or peers | Minor: `0.1.2` to `0.2.0` | Major: `1.4.2` to `2.0.0` |
| Compatible feature or deprecation | Minor: `0.1.2` to `0.2.0` | Minor: `1.4.2` to `1.5.0` |
| Compatible bug or security fix | Patch: `0.1.2` to `0.1.3` | Patch: `1.4.2` to `1.4.3` |
| Only docs, tests, CI or contributor tools | No release needed | No release needed |

These count as breaking:

- Removing or renaming a public Python import, command or `MUTEX_AI_` setting
- An incompatible change to a generated API or MCP contract, token audience, role ID or skill ID
- A migration that older code cannot run against, or a database that must be recreated
- Stricter authorization that refuses requests that were valid before

A new migration is at least a minor release. Contract IDs such as `mutex_ai.registry.v1` have their own version. Change them only when that contract breaks, not with every package release.

### Prereleases

| Stage | Example | Meaning |
| --- | --- | --- |
| Snapshot | `0.2.0.dev1` | Packaging test only. Changelog entries stay pending |
| Alpha | `0.2.0a1` | Incomplete. Anything can change |
| Beta | `0.2.0b1` | Features complete. Breaking changes only to fix serious problems |
| Candidate | `0.2.0rc1` | Becomes the final version unless a blocker is found |
| Final | `0.2.0` | No suffix |

- They sort in that order. Increase the last number for each new build of a stage, such as `0.2.0a1` to `0.2.0a2`.
- Any change, including a breaking one, can go into the next alpha of the same version.
- Write `0.2.0a1`, not `0.2.0-alpha.1`. The tag must match the version exactly.
- Do not use `.post` versions. Publish a patch instead.
- Version 1.0.0 needs every release gate closed for its stated scope.

### Never

- Reuse a version. PyPI refuses a second upload, even after deletion.
- Move or reuse a tag after anything was published from it.
- Upload to PyPI by hand. Only the release workflow publishes.

## One-time setup

Complete this before the first tag:

1. On PyPI, add a pending Trusted Publisher with owner `himanshu231204`, repository `mutex-ai`, workflow `release.yml` and environment `pypi`.
2. On GitHub, create the `pypi` environment and add a required reviewer. Without this, GitHub creates the environment on first use with no approval step, and the upload starts as soon as the checks pass.

## Release steps

Use Linux, macOS or WSL. `make package` does not run on native Windows. Replace `0.2.0` with your version.

### 1. Prepare

```bash
git switch main
git pull --ff-only
make changelog
git switch -c release/0.2.0
uv version 0.2.0
uv run --locked towncrier build --yes --version 0.2.0
```

`make changelog` previews the pending entries, which decide the version number. `uv version` updates `pyproject.toml` and `uv.lock` together. Skip the `towncrier` step for a `.dev` snapshot.

Then update the version shown in `README.md`, `mutex_ai/README.md` (the PyPI page), `docs/release-process.md`, `docs/roadmap.md` and `site/index.html`. Find any others with:

```bash
git grep -n "PREVIOUS_VERSION" -- ':!CHANGELOG.md' ':!uv.lock'
```

### 2. Check

```bash
make check
make smoke
make audit
make package TAG=v0.2.0
```

Also run `make integration` against a [disposable database](DEVELOPMENT.md#run-the-full-test-suite). Record anything that failed or was skipped.

### 3. Merge

Open a pull request from `release/0.2.0` into `main`. Include the version, scope, breaking changes, upgrade steps and known limits. Check `make package` and the release notes before merging, because the merge creates the tag. Merge when `verify` and the security checks pass. Branches that start with `release/` do not need a changelog entry.

### 4. Approve

Merging the pull request starts the release, so only an authorized maintainer does this. The [tag workflow](.github/workflows/tag-release.yml) checks that the branch is named `release/` followed by the exact version, creates the tag on the merge commit with the release notes as its message, and starts the [release workflow](.github/workflows/release.yml), which:

1. Runs all CI jobs, including the database tests
2. Confirms that the commit is on `main` and the tag matches the version
3. Waits for approval of the `pypi` environment
4. Uploads to PyPI, then creates the GitHub Release with the release notes and checksums

To approve, open the run in the Actions tab, select **Review deployments**, tick `pypi` and approve. This cannot be undone. Cancel the run instead if anything looks wrong.

It marks every version with a suffix as a prerelease.

If the tag workflow is unavailable, tag the merge commit by hand. Pushing the tag starts the same release workflow.

```bash
git switch main
git pull --ff-only
git tag -a v0.2.0 -m "mutex-ai 0.2.0"
git push origin v0.2.0
```

### 5. Verify

In a new folder outside the repository:

```bash
uv venv --python 3.12
uv pip install mutex-ai==0.2.0
uv run --no-project python -m mutex_ai check
```

Compare the files on PyPI with `SHA256SUMS` from the GitHub Release. Ask users to install an exact version, because dependencies are pinned and prereleases can break.

## If something goes wrong

| Problem | Do this |
| --- | --- |
| The tag workflow failed | For a temporary fault, rerun it. If the branch name or version was wrong, fix it in a new `release/` pull request |
| The workflow failed before the PyPI upload | For a temporary fault, rerun the failed jobs. If the code must change and nothing was published, delete the tag, fix it in a pull request and tag the new commit |
| PyPI has the files but the GitHub Release failed | Rerun only the failed `github-release` job |
| The published version is broken | Yank it on PyPI, then fix it and release the next version. Do not delete it |
| The published version has a security problem | Follow [SECURITY.md](SECURITY.md) and keep details private until the fix is available |
