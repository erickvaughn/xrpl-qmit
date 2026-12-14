# QMIT engineering roadmap

## Stage 0: Reproducible model (completed)

- [x] Candidate QSOC specification and Python state model.
- [x] 62 model-level unit tests, including 2,145 bounded claim/amount cases. The SHRINCS signer-state model and the algorithm-transition model are included. They are not rippled tests.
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

Observed channel-rule regressions are separate from the migration-policy items below. A pass is not a system-wide security guarantee, and it is not a maintainer-agreed policy.

Classical provenance, `develop` only. Upstream `XRPLF/rippled` `53ec2bd9d3279ec8a7704c1c4350f1439be11ac6`. QMIT commit `991106f6e885e8c6c45fa1140176e7dcf3093abe`. [Run 48990891726](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48990891726), Dec 12, 2026, job `baseline-and-regression` (`150684905075`), success. Untouched Beast line: `4.4s, 1 suite, 27 cases, 1953 tests total, 0 failures`. Patched Beast line: `4.8s, 1 suite, 31 cases, 2537 tests total, 0 failures` (1,953 and 2,537 Beast assertions, not independent security scenarios; 27 upstream cases plus four classical key-rotation executions). This checkout does not embed that URL. The public Actions page and merged PR #1 record it.

PQ provenance, `xrplf/alphanet-shrincs` only. Upstream `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. [Run 49011570540](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49011570540), Dec 12, 2026, job `paychan-pq` (`150751865189`), success. Beast line: `10.1s, 1 suite, 55 cases, 3665 tests total, 0 failures`. The 3,665 figure is Beast assertions in one suite execution, not 3,665 security scenarios. The 55 cases are 25 added PQ executions (12 classical-to-PQ regular key with `asfDisableMaster`, 12 multi-sign PQ with `asfDisableMaster`, 1 inline Falcon/SHRINCS case that rejects a `0xF1` UOV reference with `temMALFORMED`), plus 3 upstream PQ cases already on that pin, plus 27 other upstream PayChan cases. Amendments exercised are `testableAmendments()` with `fixCleanup3_2_0` off and on, including `featureQuantum`, `featureQuantumUOV`, `featureQuantumFalcon`, and `featureQuantumShrincs`. Cutoff, retire policy, and maintainer agreement remain pending.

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
