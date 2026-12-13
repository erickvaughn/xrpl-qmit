# Native validator migration coverage inventory

Pinned upstream: [XRPLF/rippled c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438](https://github.com/XRPLF/rippled/tree/c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438). Source inventory, not native execution. File locations below refer to that pin.

| Existing suite | Relevant source lines | Observed scope |
| --- | --- | --- |
| FalconValidatorGates | src/test/app/FalconValidatorGates_test.cpp:91-493 | Falcon manifest, lookup, publication, listing and independent amendment gates |
| Manifest | src/test/app/Manifest_test.cpp:431-489,871-1192 | Key updates and revocation, UOV key forms and reference cache |
| SetManifest | src/test/app/SetManifest_test.cpp:308-438,1027-1350 | Update, stale rejection, revocation, activation, UOV rotation |
| ValidatorKeys | src/test/app/ValidatorKeys_test.cpp:282-345 | Falcon token and SHRINCS validator-specific seed token |
| ValidatorKeysV2 | src/test/app/ValidatorKeysV2_test.cpp:634-815 | secp256k1 and Dilithium configuration cases |
| ValidatorList | src/test/app/ValidatorList_test.cpp:4046-5549 | Dilithium and UOV activation, listing, trust replacement, publisher references |
| ValidatorSite | src/test/app/ValidatorSite_test.cpp:404-485 | UOV publisher list fetching and serving |
| STValidation | src/test/protocol/STValidation_test.cpp:366-532 | secp256k1/Dilithium round-trip, Falcon round-trip, UOV reference |
| RCLValidations | src/test/app/RCLValidations_test.cpp:27-324 | Trust change and ledger ancestry/trie |
| FalconAmendment | src/test/app/FalconAmendment_test.cpp:158-187 | Existing Falcon payment-channel creation/claim cases |
| ShrincsAmendment | src/test/app/ShrincsAmendment_test.cpp:179-243,581-758 | Existing SHRINCS payment-channel cases, manifest gates, validator listing |
| ShrincsPeerGate | src/test/overlay/ShrincsPeerGate_test.cpp:182-286,333-369 | Validation, manifest, publisher and stored-manifest gate coverage |

These 12 reviewed files do not constitute an exhaustive test inventory. Test presence does not establish that any suite passed in QMIT. Do not describe the Falcon/SHRINCS channel creation or claim cases as unprecedented; the distinct PayChan companion contribution is account-rotation continuity coverage.

## Narrow native candidate

Existing STValidation protocol round-trip cases do not explicitly exercise the dedicated SHRINCS validator signing-key derivation at this pin. The SHRINCS peer test constructs an ordinary random SHRINCS key; the ValidatorKeys token test covers a validator-role seed, but has a different purpose. The new test uses the documented generateValidatorSecretKey API (include/xrpl/protocol/SecretKey.h:254-278), signs a synthetic validation, serializes, deserializes with signature checking enabled, and checks key, identity supplied by lookup, ledger hash, sequence, signing time, stateless signature length and reserialization.

The lookup is a synthetic callback, not a real ManifestCache or a trust decision. This is a single positive round-trip case with nine explicit expectations, not a validator-rotation, quorum, amendment-gating, Byzantine safety, liveness or cryptographic security proof. The baseline also runs the existing STValidation suite.

## Reproduction

Run in the pinned XRPLF Nix image used by the successful PayChan native workflow:

```sh
docker run --rm -v "$PWD:/work" -w /work \
  ghcr.io/xrplf/xrpld/nix-ubuntu@sha256:87a1c55fa7461f68afecab1227a0076ab3487618886010555ac3d668cdcfcf5c \
  bash native/run-validator-shrincs.sh
```

The runner checks the exact upstream pin, patch applicability, formatting, builds xrpld and runs xrpl.protocol.STValidation. Artifacts include test output and environment details. A prior patched checkout must be restored or replaced before rerunning. No readiness-register promotions; native run evidence is pending until the actual workflow result is recorded. Further work should cover real manifest resolution and controlled multi-node upgrade rehearsals with maintainer-aligned requirements.
