# Credential lifecycle

## Local development

`make up` initializes separate password files under ignored `.mutex-ai/`. The initializer creates new files with mode 0600. Keep the directory private. Existing volumes still require their original passwords. Never print a DSN, share these files, upload a database dump or put test administrator access in .env. See the [configuration reference](configuration-reference.md).

## Required production controls

| Material | Custodian | Boundary |
| --- | --- | --- |
| Migration and backup access | Database owner | Separate short-lived maintenance identity per zone |
| Runtime database access | Platform owner | Non-owner account without RLS bypass, limited to required grants |
| A2A trust and signing keys | Identity owner | Distinct workload identities and trust sets for operations and lab |
| Export signing material | Source owner | Signing key stays with exporter. Collector receives verification material only |
| Provider credentials | Gateway owner | Upstream keys stay in approved gateway. Agents receive restricted aliases |

Before issuing access, record purpose, owner, zone, allowed resources, expiry and rotation interval in a restricted inventory. Deliver secrets from an approved secret manager through workload identity. Refuse startup on missing material. Keep values out of prompts, trace attributes, PRs and CI artifacts.

## Rotation rehearsal

1. Create a new version and audit its identifier. Test the new identity against a disposable peer and confirm denial in the opposite zone.
2. For planned rotation, approve a time-limited overlap and distribute verification material before switching issuers. Drain old connections and refresh pooled clients.
3. Revoke the old version, expire cached grants and verify both new success and old denial. Record timestamps, key IDs and observed propagation time.
4. If validation fails, stop dispatch. Revert only to a still-trusted version within its authorized window. Otherwise reissue and test again.

Suspected compromise removes the overlap option. Revoke immediately, isolate affected workloads, preserve audit history and follow [incident response](incident-response.md). Never restore a compromised key from backup.
