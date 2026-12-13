# Native MultiSign PQ quorum regression (`c9e7eeeb5e`)

`native/multisign-pq-quorum.patch` is a test-only patch to
`src/test/app/MultiSign_test.cpp` in `XRPLF/rippled` at commit
`c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438` (`xrplf/alphanet-shrincs`). It adds five
cases to the existing `xrpl.app.MultiSign` Beast suite. It changes no production code and
adds no migration policy. The pin is not a maintainer-approved migration baseline.

`native/run-multisign-pq.sh` and `.github/workflows/native-multisign-pq.yml` follow the
PayChan PQ companion (`native/run-paychan-pq.sh`): same pin, same XRPLF Nix image
(`sha-d3a71b2`, index digest
`sha256:87a1c55fa7461f68afecab1227a0076ab3487618886010555ac3d668cdcfcf5c`), Release,
`xrpld=ON`, `tests=ON`, Conan profile `ci`. The script checks the patch applies, runs
`clang-format --dry-run --Werror` on the patched file, builds `xrpld`, and runs the whole
`xrpl.app.MultiSign` suite, so the upstream cases run with the added ones.

## What upstream already covers at this pin

- `FalconAmendment_test`, `ShrincsAmendment_test`, and `QuantumAmendment_test`: a
  SignerList with one Falcon, SHRINCS, or Dilithium signer (quorum 1), the multisigned
  verdict across amendment activation, and the amendment gate on each signature field.
- `UOVKey_test`: one mixed secp256k1, Ed25519, and UOV quorum; secp256k1 to UOV by
  SignerList with `asfDisableMaster`; preclaim reference checks.
- `MultiSign_test`: classical quorum, weights, phantom signers, master and regular key
  signers, and SignerList replacement, all with secp256k1 and Ed25519 keys.
- QMIT PR #4 (PayChan): a single PQ signer replacing the master on a channel source account.

## What this patch adds

All cases use `testableAmendments()`, which at this pin includes `featureQuantum`,
`featureQuantumFalcon`, `featureQuantumShrincs`, and `featureQuantumUOV`. Falcon, SHRINCS,
and Dilithium signers are unfunded phantom signers.

1. **Mixed quorum.** One SignerList with Ed25519, Falcon, SHRINCS, and Dilithium signers,
   quorum 3. Ed25519 plus Falcon plus SHRINCS pays; one or two signers of either family get
   `tefBAD_QUORUM` with no sequence or balance change; Falcon plus SHRINCS plus Dilithium
   alone pays; all four signers succeed.
2. **PQ quorum after the master is disabled.** A Falcon plus SHRINCS SignerList (quorum 2),
   then `asfDisableMaster`. The secp256k1 master gets `tefMASTER_DISABLED`, one PQ signer
   gets `tefBAD_QUORUM`, and Falcon plus SHRINCS pays. The PQ quorum cannot delete the
   SignerList (`tecNO_ALTERNATIVE_KEY`), so the account cannot lock itself out this way.
3. **SignerList rotation from mixed to PQ.** With the master disabled, the old quorum
   (Ed25519 plus Falcon) replaces a list of Ed25519, secp256k1, and Falcon signers with a
   weighted PQ list (Falcon 2, SHRINCS 1, Dilithium 1, quorum 3). Removed classical signers
   get `tefBAD_SIGNATURE`, alone or beside a current PQ signer. Falcon alone (weight 2) and
   SHRINCS plus Dilithium (weight 2) get `tefBAD_QUORUM`. Falcon with either other PQ signer
   pays.
4. **Bad PQ signature in a mixed quorum.** A listed Falcon or SHRINCS signer that signs with
   another key of the same algorithm, or a Falcon signer that signs with an Ed25519 key, gets
   `tefBAD_SIGNATURE`. A Falcon or SHRINCS `TxnSignature` changed after signing fails the
   submit RPC local checks (`invalidTransaction`, "Invalid signature on account" naming that
   signer). No sequence or balance changes; the untouched quorum then pays.
5. **One PQ amendment disabled.** With `featureQuantumFalcon` disabled, a SignerList may still
   list the Falcon signer (it names accounts only). Any quorum that includes the Falcon
   signature fails local checks with the generic "Invalid signature." message, while Ed25519
   plus SHRINCS pays. Each PQ signer is gated by its own amendment.

## Local observation

Offline local build, Dec 12, 2026, at the pin with this patch only in `MultiSign_test.cpp`
(GCC 15.2.0, Release, not the CI image): `./xrpld --unittest=MultiSign` reported
`27 cases, 1152 tests total, 0 failures`, exit code 0. The 27 cases are the 22 upstream
case executions plus the 5 added cases. The figure 1,152 counts Beast assertions in one
suite execution, not independent security scenarios. The GitHub Actions run of this
workflow is the public record; this local result is not.

One detail the run showed: an amendment-gated PQ signer and a PQ signature that fails to
verify both stop at the submit RPC local checks, but with different messages. The gated
case reports the generic "Invalid signature." and the failed verification names the signer
account.

## What this does not claim

No vulnerability, no new ledger object, no retire policy or cutoff, no classical-signature
retirement, no `lsfForceQuantum`, and no live-network behavior. UOV signers are not part of
this patch; upstream `UOVKey_test` covers a mixed UOV quorum. Passing tests are not a
system-wide security guarantee.
