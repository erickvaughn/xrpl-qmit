# Mixed-key manifest rejection regression

Pinned XRPLF/rippled `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. Test-only; no protocol changes. Existing `Manifest_test.cpp` covers invalid signatures, malformed deserialization, stale sequences and revocation (including the apply case at lines 1271-1378). QMIT PR #10 covers mixed signing-key continuity under a fixed classical master. This companion uses four mixed classical/PQ master and signing key combinations, with synthetic keys, to check rejection and preservation of actual ManifestCache state. It does not claim novel protocol behavior or network consensus safety.

For Falcon and SHRINCS, test classical master with PQ signing key and PQ master with classical signing key. Establish a valid manifest, then verify rejection of malformed input, mismatched master/signing credentials and sequence regression; compare cache sequence, master/signing mappings and revocation state. Follow with a valid update, revocation and rejection of a later ordinary manifest. Cache fallback to the supplied key is not a network trust decision. CONS-03 candidate partial component evidence only; no readiness promotion.

## Reproduce

Run `bash native/run-validator-manifest-negative.sh` inside the same pinned XRPLF Nix image as the manifest continuity runner. It checks patch application, clang-format, builds xrpld, and runs the existing Manifest suite plus four new case executions. The workflow preserves source pin, build provenance and test logs.

## Observed result

At QMIT `185a1903017260e981e0f6617094a87f7078b4cf`, [run 49162690391, job 151235043942](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49162690391/job/151235043942) passed formatting, compilation and `xrpl.app.Manifest` with 35 cases, 873 assertions and zero failures. The log includes both signing-key and master-key rejection cases for Falcon and SHRINCS. Totals include upstream cases. This run applies the rejection patch independently of #10. It supplies component evidence only.
