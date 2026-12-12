# Native payment-channel regression

Two test-only patches extend the existing `xrpl.app.PayChan` Beast suite in
`XRPLF/rippled`. They exercise actual transaction processing, claim signatures,
ledger entries, account balances, and fees. They add no migration policy.

`paychan-key-rotation.patch` is the classical suite below, pinned to
`53ec2bd9`, and is unchanged. `paychan-pq-alphanet-shrincs.patch` is the
companion suite at the end of this file, pinned to `c9e7eeeb5e` on
`xrplf/alphanet-shrincs`.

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

The statements in this section are about `paychan-key-rotation.patch` only. They are not the `alphanet-shrincs` results later in this file.

Observed execution, Dec 12, 2026: [GitHub Actions run 48990891726](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48990891726), job `baseline-and-regression` (`150684905075`), conclusion success. QMIT commit `991106f6e885e8c6c45fa1140176e7dcf3093abe`. Upstream revision: `XRPLF/rippled` `develop` at `53ec2bd9d3279ec8a7704c1c4350f1439be11ac6`. This git checkout does not embed that run URL. The public Actions page and the description of merged PR #1 are the record.

Beast log lines from that run. Untouched suite: `4.4s, 1 suite, 27 cases, 1953 tests total, 0 failures`. Patched suite: `4.8s, 1 suite, 31 cases, 2537 tests total, 0 failures`. With thousands separators those assertion totals are 1,953 and 2,537. They are Beast assertions inside one suite execution, not independent security scenarios. The patched total is the 27 upstream cases plus four classical key-rotation case executions. `rust=OFF`. This pin has no PQ amendment.

No classical-signature retirement, `lsfForceQuantum`, anchoring implementation, or live network is tested. This is a conventional payment-channel regression baseline, not evidence that QSOC is necessary or that a vulnerability exists, and not a system-wide security guarantee. Migration-policy tests, including a cutoff, remain pending.

SHRINCS signer state and multi-algorithm account transitions are modeled in Python (`shrincs_state_model.py`, `algo_transition_model.py`). They are not part of this patch. The patch remains limited to 33-byte secp256k1 and Ed25519 claim keys.

## PQ companion (`c9e7eeeb5e`)

`native/paychan-pq-alphanet-shrincs.patch` applies to `XRPLF/rippled` commit `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438` (`xrplf/alphanet-shrincs`). That commit stacks Dilithium (`featureQuantum`), on-chain manifests, UOV (`featureQuantumUOV`), Falcon (`featureQuantumFalcon`), and SHRINCS (`featureQuantumShrincs`). It is not a maintainer-approved migration baseline. The classical patch above stays pinned to `53ec2bd9` and is not modified.

The branch builds a Rust crate, `crates/shrincs`, imported as `rs-shrincs` through Corrosion. `rustc` and `cargo` are required. There is no `rust=OFF` CMake option on this commit. The workflow uses the branch's Nix image `ghcr.io/xrplf/xrpld/nix-ubuntu:sha-d3a71b2`, pinned to index digest `sha256:87a1c55fa7461f68afecab1227a0076ab3487618886010555ac3d668cdcfcf5c`. That image carries Rust 1.97.1, Clang, CMake, Ninja, Conan, and clang-format 23.1.0. The build is Release, `xrpld=ON`, `tests=ON`, Conan profile `ci`.

`Env::close()` runs at each transaction boundary. `CanonicalTXSet` orders a closing ledger by a salted account key, so two accounts' transactions in one open ledger can apply in a different order than they were submitted.

### Observed run

[GitHub Actions run 49011570540](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49011570540), job `paychan-pq` (`150751865189`), conclusion success, Dec 12, 2026. QMIT commit `697a2fc2fffe062d54311c0a93936ee00faa759b`. Tested upstream revision: `XRPLF/rippled` branch `xrplf/alphanet-shrincs` at `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`.

Beast log line: `10.1s, 1 suite, 55 cases, 3665 tests total, 0 failures`. The figure 3,665 is the number of Beast assertions in that one suite execution. It is not 3,665 independent security scenarios.

The 55 cases split as 25 + 3 + 27:

- 25 added by this patch. 12 are classical-to-PQ regular key rotations with `asfDisableMaster` (secp256k1 and Ed25519, Falcon, SHRINCS, and UOV, with `fixCleanup3_2_0` off and on). 12 are multi-sign PQ signer-list rotations with `asfDisableMaster` (the same matrix). 1 is the inline Falcon and SHRINCS create-and-claim case, which also rejects a `0xF1` UOV reference with `temMALFORMED`.
- 3 upstream PQ cases already on this pin: Dilithium channel authorize and verify, refusal of UOV channel authorize and verify, and refusal of UOV key forms as a channel `PublicKey`.
- 27 other upstream PayChan cases.

Amendment scope: those 24 rotation executions use `testableAmendments()` without `fixCleanup3_2_0`, and the same set with `fixCleanup3_2_0` enabled. On this commit both sets include `featureQuantum`, `featureQuantumUOV`, `featureQuantumFalcon`, and `featureQuantumShrincs`. The inline execution uses `testableAmendments()` and checks that those three PQ amendments are enabled. That is not every amendment combination.

Limits: a passing suite is not a system-wide security guarantee. The run does not establish a retire policy, a cutoff, classical-signature retirement, `lsfForceQuantum`, anchoring, or behavior on a live network. It is not evidence that QSOC or a new ledger object is required. Matrix rows that remain `Pending` are migration-policy tests and are not covered by this pass.

### What the C++ tests prove

All three cases are inside `xrpl.app.PayChan`. The workflow runs that whole suite, so the upstream cases on this commit run with the added ones.

1. **Regular key.** Create a payment channel whose `sfPublicKey` is classical (`secp256k1` or Ed25519) and sign a cumulative off-ledger claim for the full funded amount before the account key changes. Then set the source account's regular key to a Falcon key, a SHRINCS key, or a published UOV `PQPublicKey` key id (`PQKeySet`), and set `asfDisableMaster` with the master key. The master key then fails with `tefMASTER_DISABLED`. The new key can submit a transaction for the account. The channel's `sfPublicKey`, source, and destination are unchanged. An off-ledger claim signed by the new key does not pay the channel. Falcon and SHRINCS signatures verify, and `doApply` then rejects the key mismatch: `temBAD_SIGNER`, or `tecNO_PERMISSION` when `fixCleanup3_2_0` is enabled. A result of `temBAD_SIGNATURE` would mean the PQ signature itself did not verify. A UOV 21-byte account reference (`0xF1` and the 20-byte key id) is `temMALFORMED`, because `enabledPublicKeyType` does not accept a UOV key as a channel public key even while `featureQuantumUOV` is enabled. The original classical claim then pays the full balance. The destination close refunds nothing to the source.

2. **Signer list.** The same pre-existing classical channel, the same off-ledger claim, and the same rejections, after the source account's signer list is that PQ key and the master key is disabled. The PQ signer can submit a multi-signed transaction for the account. It still cannot authorize an off-ledger claim on the channel. Falcon and SHRINCS signers are unfunded phantom signers. The UOV signer is the funded account that published the key.

3. **Inline keys and the published-once boundary.** With `featureQuantumFalcon` and `featureQuantumShrincs` enabled, `PaymentChannelCreate` and `PaymentChannelClaim` succeed for an inline Falcon key (header `0x09`, 897-byte public key, 666-byte padded signature over the raw claim message) and an inline SHRINCS key (header `0xF7`, 49-byte public key, 5777-byte stateless signature over the SHA-512 half of the claim message). The same environment rejects a UOV 21-byte reference on `PaymentChannelCreate`.

Each case runs for `secp256k1` and Ed25519 claim keys, and for Falcon, SHRINCS, and UOV account keys, with `fixCleanup3_2_0` off and on. The inline case runs once with `testableAmendments()`, which includes the three PQ amendments.

These cases complement the classical suite. They show that installing a PQ account key does not rewrite an existing channel key, and that inline Falcon and SHRINCS keys can be channel keys while a UOV reference cannot. They do not add a retire policy, a cutoff, or a new ledger object, and they are not evidence that QSOC is necessary.

### Running

On Linux with Docker, from the QMIT checkout:

```sh
docker run --rm -v "$PWD:/work" -w /work \
  ghcr.io/xrplf/xrpld/nix-ubuntu@sha256:87a1c55fa7461f68afecab1227a0076ab3487618886010555ac3d668cdcfcf5c \
  bash native/run-paychan-pq.sh
```

The script clones `XRPLF/rippled` under `native-work/rippled-pq` if needed, fetches the pin (it is not assumed to be on the default branch), and stops if that checkout has local edits. A completed run leaves the patch applied. Reverse it with `git -C native-work/rippled-pq apply -R ../../native/paychan-pq-alphanet-shrincs.patch` before rerunning. It records `rustc` and `cargo`, applies the patch, builds `xrpld`, and runs `build/xrpld --unittest=xrpl.app.PayChan --unittest-jobs=1`. Set `QMIT_BUILD_JOBS` to control parallelism (default 3). Logs go to `native-results/pq/`. A `patched.status` file is written only after the suite passes.

Local `git apply --check` still applies this patch to `c9e7eeeb5e` and the classical patch to `53ec2bd9`. Those checks do not compile rippled. The compilation and the Beast pass cited above are the Actions run, not a local build of this checkout.
