# QMIT v0.1 | Quantum Migration Invariant Testing

Unofficial research prototype for discussion with XRPL maintainers. Proposed contributor: Erick Vaughn (confirm public attribution before publication). No mainnet changes or network requests. Python 3.9+, standard library only.

## Run

```sh
python -m unittest -v qsoc_state_model test_qmit
```

20 unit tests, including 2,145 bounded claim/amount combinations in one test. The older 12 QSOC tests are preserved. These are model-level tests, not actual rippled regression tests. The model abstracts signatures, account policy, expiry, and closure into boolean inputs. The comparison is arithmetic, not a benchmark or simulation of real users.

## Research question

Discussion #295 §3.18.5 adds post-quantum claim signature support. Does a separate migration policy need to protect already-issued, classical-key, off-ledger claims on existing fixed-destination XRP payment channels when classical claims are disabled? Evaluate settling/reopening first, and compare with pre-cutoff claim anchoring only if delayed settlement has a demonstrated use case.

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

- https://github.com/XRPLF/XRPL-Standards/discussions/295 (§3.18.5, reviewed 2026-12-12)
- https://xrpl.org/docs/references/protocol/transactions/types/paymentchannelclaim
- https://xrpl.org/docs/references/protocol/ledger-data/ledger-entry-types/paychannel
- https://github.com/XRPLF/rippled (source repository; not cloned or built here)

No audit, live testnet, C++ integration, or confirmed maintainer interest is claimed. The original QSOC specification is included for context; this README supersedes any implication that its anchoring feature is already proven necessary.
