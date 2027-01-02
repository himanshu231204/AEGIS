# Dependency and build integrity

## Contribution checks

1. Explain the dependency, alternatives, upstream owner, license and runtime privileges. Review installation scripts, transitive packages and new indexes before installing.
2. Use a focused `uv lock --upgrade-package NAME` for upgrades. Review hashes and sources in [uv.lock](../uv.lock). Keep both compatibility requirements files consistent with [project dependencies](../pyproject.toml).
3. Run `uv lock --check`, `make sync smoke` and `make check`. For ADK or A2A changes include the actual protocol exchange, contract diff and full disposable CI result. Do not waive failed dependency checks.
4. The [security workflow](../.github/workflows/security.yml) runs CodeQL on Python and workflow files. It also runs `make audit`, which checks every locked dependency against known vulnerabilities on pull requests, on main and weekly. Review workflow changes as executable code. Pin third-party actions by full commit, keep token permissions minimal and keep untrusted pull requests away from private runners and deployment secrets.

## Release evidence

Generate a machine-readable SBOM in SPDX or CycloneDX for each final artifact including base image, operating system packages and installed transitive packages. Record version, source, license, digest, generator version and commit. Compare against the previous inventory and review current advisories in an approved service. Lockfiles alone do not describe the shipped image.

Record each finding with affected component, reachability assessment, fix version, owner and due date. Block a release on a compromised source, unverifiable provenance or unresolved unacceptable risk. Exceptions require a named reviewer, compensating controls and expiry. Verify signatures and provenance against the approved builder identity before distribution.

SBOM generation, advisory enforcement and artifact signing are release requirements still awaiting qualification. On suspected compromise suspend publication, isolate affected artifacts, revoke exposed credentials and rebuild from reviewed inputs. Follow [incident response](incident-response.md).
