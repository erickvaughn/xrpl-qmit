# Native payment-channel regression

This test-only patch extends the existing `xrpl.app.PayChan` Beast suite in
`XRPLF/rippled`. It exercises actual transaction processing, claim signatures,
ledger entries, account balances, and fees. It adds no migration policy.

## Reproducible baseline

- Upstream commit: `53ec2bd9d3279ec8a7704c1c4350f1439be11ac6` (develop, selected for this experiment; not a maintainer-approved migration baseline).
- Toolchain: XRPLF `ghcr.io/xrplf/xrpld/nix-ubuntu:sha-235164e`, pinned to manifest digest `sha256:e89aba53a27fa89d28fc6c92be3300a0e7e1463e16d9a18da64efc059a2883b6`.
- Linux x86-64, Clang, C++23, Conan `ci` profile, upstream `conan.lock`, Release build, `xrpld=ON`, `tests=ON`, `rust=OFF`.
- Suite: `build/xrpld --unittest=xrpl.app.PayChan --unittest-jobs=1`.
- The untouched upstream suite runs first. The patch is then applied and the same suite is rebuilt and rerun.
- The new test runs with `testableAmendments() - fixCleanup3_2_0` and with `fixCleanup3_2_0` enabled, for both secp256k1 and Ed25519 channel claim keys. Existing upstream tests retain their original amendment configurations.

## Coverage

1. Create a channel with an independent key and sign a cumulative claim before source-account key rotation.
2. Rotate the source's regular key with its master key disabled. Confirm old transaction authority fails, new authority succeeds, and the channel `PublicKey` and parties remain unchanged.
3. Reject a claim signed with the new regular key and a valid channel-key signature for a different channel ID. Check ledger balances and amendment-dependent fees.
4. Redeem the original claim partially, reject replay, and redeem again after enabling destination DepositAuth.
5. Reject source payments before deposit preauthorization, allow them after preauthorizing the source account, and reject them again after revocation. Destination redemption still succeeds.
6. Check cumulative payouts, fixed funding, transaction fees, and the residual source refund on destination close.

The upstream suite already contains basic DepositAuth and credential tests; this patch adds their interaction with independent claim keys and regular-key rotation.

## Running

On Linux with Docker, from the QMIT checkout:

```sh
docker run --rm -v "$PWD:/work" -w /work \
  ghcr.io/xrplf/xrpld/nix-ubuntu@sha256:e89aba53a27fa89d28fc6c92be3300a0e7e1463e16d9a18da64efc059a2883b6 \
  bash native/run-paychan.sh
```

The script requires a clean source checkout under `native-work/rippled`. It stops rather than overwriting edits. A completed run leaves the tested patch applied; reverse it with `git -C native-work/rippled apply -R ../../native/paychan-key-rotation.patch` before rerunning. Set `QMIT_BUILD_JOBS` to control parallelism (default 3).

The GitHub Actions workflow uploads tool versions, resolved dependency graph, feature definitions, build logs, separate baseline/patched test logs, and the exact tested patch. A `*.status` file is written only after that phase passes.

## Evidence status and limits

Native build execution is pending. Local checks verify patch applicability, C++ formatting, and whitespace; these do not establish that the code compiles or that the native tests pass. The local Windows environment lacks a C++ toolchain and WSL, so native execution uses GitHub Actions.

No PQ branch, classical-signature retirement, `lsfForceQuantum`, anchoring implementation, or live network is tested. This is a conventional payment-channel regression baseline, not evidence that QSOC is necessary or that a vulnerability exists.

SHRINCS signer state and multi-algorithm account transitions are modeled in Python (`shrincs_state_model.py`, `algo_transition_model.py`). They are not part of this patch. The patch remains limited to 33-byte secp256k1 and Ed25519 claim keys.
