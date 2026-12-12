# QMIT v0.1 | Quantum Migration Invariant Testing

[![QMIT model tests](https://github.com/erickvaughn/xrpl-qmit/actions/workflows/tests.yml/badge.svg)](https://github.com/erickvaughn/xrpl-qmit/actions/workflows/tests.yml)
[![License: ISC](https://img.shields.io/badge/License-ISC-blue.svg)](LICENSE)

Independent research and regression-test development for post-quantum migration safety on the XRP Ledger. Maintained by Erick Vaughn. Unofficial; not affiliated with or endorsed by Ripple or the XRPL Foundation.

**Scope:** candidate payment-channel migration invariants, not a production implementation or a confirmed vulnerability. No mainnet changes or network requests. Python 3.10+, standard library only.

## Start here

| Resource | Purpose |
| --- | --- |
| [QSOC companion proposal](XLS-QSOC-Companion-Proposal.md) | Candidate claim continuity policy, with alternatives and limitations |
| [Test matrix](test-matrix.csv) | Model coverage and pending native regression cases |
| [Engineering roadmap](ROADMAP.md) | Maintainer alignment, native baseline, comparison and upstream contribution |
| [Contributing](CONTRIBUTING.md) | Reproduction, evidence and review requirements |
| [License](LICENSE) | ISC |

The [first CI run](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48947483023) passed on Python 3.10, 3.11, 3.12, 3.13 and 3.14. These are five executions of the same model suite, not five independent cryptographic validations.

## Run

```sh
python -m unittest -v qsoc_state_model test_qmit
```

20 unit tests, including 2,145 bounded claim/amount combinations in one test. The older 12 QSOC tests are preserved. These are model-level tests, not actual rippled regression tests. The model abstracts signatures, account policy, expiry, and closure into boolean inputs. The comparison (`test_illustrative_arithmetic_only`) checks arithmetic only; it does not execute competing policy paths, reopen channels, benchmark performance, or simulate real users. DepositAuth coverage distinguishes destination-submitted claims from source-submitted payments using abstract flags; credential lookup and amendment-specific behavior require native tests.

## Research question

Discussion #295 Â§3.18.5 adds post-quantum claim signature support. Does a separate migration policy need to protect already-issued, classical-key, off-ledger claims on existing fixed-destination XRP payment channels when classical claims are disabled? Evaluate settling/reopening first, and compare with pre-cutoff claim anchoring only if delayed settlement has a demonstrated use case.

## Example (XRP, cumulative claim)

Funded 10,000; paid 2,000; genuine cumulative claim 6,000. Without a migration path, a hypothetical hard cutoff can block the remaining 4,000. If valid-looking legacy claims are accepted after classical compromise, a dishonest recipient holding a forged cumulative claim of 10,000 could collect 4,000 beyond genuine entitlement. This is not a demonstrated vulnerability in today's rippled. Funds still go to the fixed destination. Anchoring 6,000 before compromise limits additional payment to 4,000, subject to destination authorization and expiry. Settling the claim before cutoff achieves the same arithmetic result without new state. Anchoring does not confer an extension or guarantee of redemption, and cannot distinguish a forgery already valid before cutoff.

## Next engineering tasks (not yet executed)

1. Ask maintainers for their current retirement plan and appropriate source commit. Pin that commit, amendment set, and build instructions in the report. Do not treat moving develop as a reproducible baseline.
2. Reproduce existing PayChan tests in the project's C++ harness. Compare source account rotation with channel public key state; verify actual claim signing and validation, including independent channel key and quantum-enabled branch if available.
3. Add migration-policy tests only against an agreed implementation or isolated candidate patch. Track transaction outcomes, ledger effects, actual transaction fees, and source/destination balances. Test boundary ledger indexes, previous-ledger close times (including equality), source/destination close, expiry cleanup, deposit restrictions, source voluntary payments, funding/renewal, and nested authorization paths where supported. Verify `Amount` (signed ceiling) versus `Balance` (requested cumulative payout) and check wrong channel IDs/signatures.
4. Compare actual operating costs of settlement/reopen, candidate channel key rotation (not an existing assumed feature), and claim anchoring. Count transactions, resource overhead and interrupted service. Keep the simpler solution unless evidence supports new state.
5. Report tests and untested paths. Seek review before proposing changes to consensus.

See test-matrix.csv for the initial implementation backlog. Public inventory work in Discussion #295 is complementary; no originality claim is made.

## Sources

- https://github.com/XRPLF/XRPL-Standards/discussions/295 (Â§3.18.5, reviewed 2026-12-12)
- https://xrpl.org/docs/references/protocol/transactions/types/paymentchannelclaim
- https://xrpl.org/docs/references/protocol/ledger-data/ledger-entry-types/paychannel
- https://github.com/XRPLF/rippled (source repository; not cloned or built here)

No audit, live testnet, C++ integration, or confirmed maintainer interest is claimed. The original QSOC specification is included for context; this README supersedes any implication that its anchoring feature is already proven necessary.
