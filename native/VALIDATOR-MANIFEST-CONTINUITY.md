# Native manifest signing-key continuity

Target: [XRPLF/rippled c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438](https://github.com/XRPLF/rippled/tree/c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438).

Existing native tests already cover ManifestCache signing-key replacement, stale manifests and revocation (Manifest_test.cpp:430-491,1271-1378), algorithm-specific gating (FalconValidatorGates_test.cpp, ShrincsAmendment_test.cpp), and validator listing (ValidatorList_test.cpp). This patch extends the existing Manifest suite with a mixed-algorithm sequence, integrating actual cache resolution with serialized validation signature checking. It does not change protocol behavior.

## Test scenario

A synthetic secp256k1 master identity remains unchanged. Its signing key progresses through three signed manifests:

| Sequence | Signing key | Expected behavior |
| --- | --- | --- |
| 1 | secp256k1 | Manifest accepted; validation resolves to the original master identity |
| 2 | Falcon | New signing key mapped to the same master; old mapping removed |
| 3 | SHRINCS (validator-specific derivation) | New signing key mapped to the same master; old mapping removed |
| replay 2 | Falcon | Stale manifest rejected; sequence and current mapping unchanged |
| revocation | None | Master marked revoked; latest signing key no longer maps to master |
| replay 3 | SHRINCS | Stale manifest rejected; revocation remains |

Each of the three current signing keys signs a synthetic STValidation. The serialized validation is deserialized with signature and canonical-order checking enabled and the node identity is obtained from the actual ManifestCache::getMasterKey lookup. The case checks accepted manifest sequences, signing key mappings, cryptographic round trips and revocation state. It has 22 direct expectation sites; the round-trip helper runs three times and the upstream manifest helpers perform additional checks.

## Evidence boundary

The patch tests component behavior in one process with synthetic keys, not consensus participation. It intentionally keeps the master key classical to isolate signing-key rotation. The cache falls back to the supplied key when no signing-to-master mapping exists; this is not a trust verdict. No claim is made that old signatures become cryptographically invalid, that a validator list changes, that a master-key replacement is verified, or that a live network reaches quorum. Amendment-gate testing is separate. No private findings are included.

The upstream source pin, build environment and test logs are recorded by the runner. Native compilation and execution are pending. No readiness-register promotion is made.

## Reproduce

```sh
docker run --rm -v "$PWD:/work" -w /work \
  ghcr.io/xrplf/xrpld/nix-ubuntu@sha256:87a1c55fa7461f68afecab1227a0076ab3487618886010555ac3d668cdcfcf5c \
  bash native/run-validator-manifest.sh
```

The runner checks patch applicability and formatting, builds xrpld, and runs xrpl.app.Manifest. Restore or replace the patched source checkout before repeating a completed run.
