# Release process

The project is unreleased. A milestone, successful build or package version does not establish production support. See the [changelog](../CHANGELOG.md) and [security policy](../SECURITY.md).

## Candidate procedure

1. The release lead selects a reviewed commit and records the intended scope, support window and previous verified revision. Use major versions for breaking changes, minor for compatible features and patch for compatible fixes. Mark prereleases explicitly. Document breaking changes even before 1.0.
2. Review ADK and A2A compatibility, contract diffs, client upgrade order, database compatibility and rollback limits. Add operator-visible changes to the changelog.
3. From a clean checkout execute the [test matrix](testing-strategy.md). Attach CI run, commit, dependency lock digest, migration ledger, sanitized results and any skipped tests.
4. Build immutable artifacts once. Produce a [dependency inventory](dependency-security.md), provenance and signatures. A second reviewer verifies the digest and signer independently. Packaging and signing automation remain pending.
5. Record each [release gate](production-readiness.md). Require a separate reviewer and service owner before approving a pilot. Never promote on incomplete evidence.

## Publish and withdraw

Only an authorized maintainer may tag the reviewed revision and publish matching artifacts, checksums, support dates, upgrade instructions, known limitations and rollback steps. Never move a published tag. Verify the downloaded artifact against the reviewed digest before rollout.

For a defect, pause distribution, mark the affected versions, notify operators and revert to a verified compatible artifact. Use [recovery](disaster-recovery.md) when schema compatibility prevents rollback. Record the action and publish a new version after regression testing. Sensitive reports follow private disclosure.
