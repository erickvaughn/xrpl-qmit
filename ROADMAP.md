# QMIT engineering roadmap

## Stage 0: Reproducible model (completed)

- [x] Candidate QSOC specification and Python state model.
- [x] 63 model-level unit tests, including 2,145 bounded claim/amount cases. The SHRINCS signer-state model and the algorithm-transition model are included. They are not rippled tests.
- [x] Initial 16-row regression matrix.
- [x] ISC license and automated CI across Python 3.10–3.14.
- [x] [First successful CI run](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48947483023).

## Stage 1: Maintainer alignment (pending)

- [ ] Ask Discussion #295 maintainers whether legacy channel retirement already has an implementation or agreed design.
- [ ] Identify the reference rippled commit, feature flags, build environment, and appropriate native unit test entry point.
- [ ] Confirm whether any delayed-settlement use case justifies preserving claims without immediately paying them.
- [ ] Agree on scope and upstream contribution conventions.

Exit criterion: documented reference implementation and test scope; avoid duplicating existing work.

## Stage 2: Native baseline and migration tests (pending)

A candidate companion patch for `XRPLF/rippled` `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438` is in `native/`. It exercises existing Falcon, SHRINCS, and UOV payment-channel rules. It is not a maintainer-agreed migration policy.

1. Reproduce existing payment-channel unit tests on the pinned source revision.
2. Demonstrate the independence of the account signing credential and channel claim key, using only synthetic test accounts.
3. Record signed cumulative amount versus requested cumulative payout, wrong-channel rejection, partial claim and replay behavior.
4. Test close/expiry at exact parent-ledger close-time boundaries, source/destination closure, third-party expiry cleanup, deposit restrictions, and fee/refund conservation.
5. On the agreed PQ branch or isolated candidate policy, exercise the cutoff ledger at C-1, C and C+1. Simulate a compromised classical signer using a legitimate test signing key, not an attack against a real key.
6. Record expected and observed transaction results, channel entries, account balances, fees, and enabled features. Distinguish rejection before apply from fee-consuming outcomes.

Exit criterion: reproducible native test report with source commit, commands, logs, matrix status and any unresolved discrepancies.

## Stage 3: Compare migration strategies (pending)

Evaluate settlement/reopening first. Compare channel-key rotation or pre-cutoff claim anchoring only where needed. Measure transaction counts, ledger growth, operational interruption, and whether existing expiration conditions remain intact. If no continuity need is demonstrated, recommend migration tooling and tests rather than a new amendment.

## Stage 4: Upstream contribution (pending)

Submit a small native regression-test PR or design note based on maintainer feedback. Update the proposal only if the evidence supports a protocol change. Release artifacts with traceable revisions and publish results that distinguish model, native harness, and test-network measurements.

Completion of Stage 0 does not imply that any proposed migration policy is secure, necessary, implemented, or accepted by XRPL maintainers.
