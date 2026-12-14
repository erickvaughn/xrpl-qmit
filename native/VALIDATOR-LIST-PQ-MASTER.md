# Native post-quantum validator master replacement

Target: [XRPLF/rippled c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438](https://github.com/XRPLF/rippled/tree/c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438).

Existing ValidatorList_test.cpp:4558-4650 already tests a publisher replacing a classical master with a UOV reference. FalconValidatorGates_test.cpp:388-482 and ShrincsAmendment_test.cpp:676-758 exercise algorithm-specific listing and activation. This test-only patch combines the existing replacement pattern with inline Falcon and SHRINCS keys and the corresponding feature gates.

A synthetic trusted publisher signs successive lists. The first contains a classical validator and an unchanged peer. The second removes the classical validator and lists a new PQ master, with a separately derived signing key. For each algorithm, test with its feature enabled and disabled:

- Initial trust includes both original masters.
- Replacing the list removes the old master and preserves the unaffected peer.
- The replacement is trusted only when the algorithm's feature is active.
- Falcon: a subsequent updateTrusted after activation is expected to re-evaluate the stored list without a new publication.
- SHRINCS: distinguish standalone activation from receipt of a fresh signed list under active rules; test both paths separately, with unchanged peer trust.
- The new signing key is resolved via the actual ManifestCache.

There are two algorithm test cases, each with two initial feature states, plus an additional refreshed-list transition. The revised assertions remain pending native execution. A new master has a different identity; there is no claim that the old identity survives or that control of two masters is cryptographically linked. The publisher explicitly authorizes the replacement. No proof of quorum or liveness is claimed. This is single-process component verification using synthetic keys, not a network rehearsal or recommendation to rotate before feature activation. In the disabled case the old identity is removed while the new one is not yet trusted; that is a component-level expected result, not a safe operational sequence.

## Verification scope

The original [native run](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49028873385) compiled and executed 39 cases with 8,754 Beast assertions and three failures. The revised test records the algorithm-specific activation behavior rather than treating all algorithms as interchangeable. The original failure remains part of the evidence. The refreshed-list scenario is an unverified expectation until the new native run completes. No network-level or security conclusion is established.

## Reproduction

Run using the pinned XRPLF Nix image in the workflow:

```sh
docker run --rm -v "$PWD:/work" -w /work \
  ghcr.io/xrplf/xrpld/nix-ubuntu@sha256:87a1c55fa7461f68afecab1227a0076ab3487618886010555ac3d668cdcfcf5c \
  bash native/run-validator-list-pq.sh
```

The runner verifies the source pin and patch applicability, checks formatting, builds xrpld, and executes xrpl.app.ValidatorList. Revised native CI pending; no readiness-register promotion. Restore or replace the patched checkout before repeating the run.
