# QMIT v0.1 | Quantum Migration Invariant Testing

[![QMIT model tests](https://github.com/erickvaughn/xrpl-qmit/actions/workflows/tests.yml/badge.svg)](https://github.com/erickvaughn/xrpl-qmit/actions/workflows/tests.yml)
[![License: ISC](https://img.shields.io/badge/License-ISC-blue.svg)](LICENSE)

Independent research and regression-test development for post-quantum migration safety on the XRP Ledger. Maintained by Erick Vaughn. Unofficial; not affiliated with or endorsed by Ripple or the XRPL Foundation.

**Scope:** candidate payment-channel migration invariants, not a production implementation or a confirmed vulnerability. No mainnet changes or network requests. Python 3.10+, standard library only.

## Start here

| Resource | Purpose |
| --- | --- |
| [QSOC companion proposal](XLS-QSOC-Companion-Proposal.md) | Candidate claim continuity policy, with alternatives and limitations |
| [SHRINCS signer requirements](SHRINCS-XRPL-Signer-Requirements.md) | Off-ledger counter rules, and why XRPL sequence fields are not that counter |
| [Test matrix](test-matrix.csv) | Model coverage and pending native regression cases |
| [Engineering roadmap](ROADMAP.md) | Maintainer alignment, native baseline, comparison and upstream contribution |
| [Contributing](CONTRIBUTING.md) | Reproduction, evidence and review requirements |
| [License](LICENSE) | ISC |

The [first CI run](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48947483023) passed on Python 3.10, 3.11, 3.12, 3.13 and 3.14. These are five executions of the same model suite, not five independent cryptographic validations.

## Run

```sh
python -m unittest -v qsoc_state_model test_qmit shrincs_state_model test_shrincs_state algo_transition_model test_algo_transition
```

62 unit tests, including 2,145 bounded claim/amount combinations in one test. The older 12 QSOC tests are preserved. These are model-level tests, not rippled regression tests. The QSOC model abstracts signatures, account policy, expiry, and closure into boolean inputs. The comparison (`test_illustrative_arithmetic_only`) checks arithmetic only; it does not execute competing policy paths, reopen channels, benchmark performance, or simulate real users. DepositAuth coverage distinguishes destination-submitted claims from source-submitted payments using abstract flags; credential lookup and amendment-specific behavior require native tests.

## Signer state and algorithm transitions

`shrincs_state_model.py` treats a SHRINCS stateful counter as off-ledger signer state. The counter increases, is written to durable storage before an FXMSS signature, and is not reused for two different messages. Account `Sequence` is not that counter. `tem`, `tef`, and `ter` results, `LastLedgerSequence` expiry, and fee-bumped replacements leave `Sequence` unchanged while the signed bytes can change. A restored seed or a second device can roll the counter back. One `RegularKey` or `SignerList` key can sign for more than one account. `TicketSequence` transactions use `Sequence` 0. Off-ledger `PaymentChannelClaim` authorizations do not advance `Sequence`. The model verifier does not see reuse. After 32 or 256 stateful signatures (the unbalanced-tree budgets in SHRINCS.md v0.2.0), signing continues on the stateless path under the same 48-byte public key. Uncertain state uses that path. A compromised key refuses both paths until the operator retires it, because both paths use the same secret. Details and the limits of those statements are in [SHRINCS-XRPL-Signer-Requirements.md](SHRINCS-XRPL-Signer-Requirements.md).

`algo_transition_model.py` uses the five AlphaNet key moves from the XRPLF quantum-migration page (updated 7 December 2026) as labels: ML-DSA-44, secp256k1, UOV, secp256k1, Falcon, with SHRINCS marked next. Those moves are validator, publisher, and node keys. The page does not define account `RegularKey`, `SignerList`, or `PaymentChannel` rules. The model advances one ledger index and does not reset the chain. A channel public key created earlier stays in place when the source account's regular key or signer list later changes. A candidate retire policy, not rippled, stops new claim authorization after a real signing-key change and leaves the channel object in place. At rippled `53ec2bd9`, `publicKeyType` accepts only 33-byte keys, so a 49-byte SHRINCS field is rejected and the account is left unchanged. A gate that accepts other lengths is hypothetical and is labeled as such.

The native PayChan patch on main is unchanged. It still covers one classical regular-key rotation for secp256k1 and Ed25519 channel claim keys. A companion patch, `native/paychan-pq-alphanet-shrincs.patch`, targets `xrplf/alphanet-shrincs` at `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. Observed passes stay on separate pins: classical [run 48990891726](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48990891726) and PQ [run 49011570540](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49011570540). Beast assertion counts, case splits, and limits are in [native/README.md](native/README.md). Migration-policy tests remain pending.

Separate from that pin, the PQ branches carry keys in two ways. Falcon (`xrplf/falcon` at `f8b9b53bea`) and SHRINCS (`xrplf/alphanet-shrincs` at `c9e7eeeb5e`) are inline: 897 bytes with header `0x09`, or 49 bytes with header `0xF7`. Dilithium (PR #8815) and UOV (PR #8825 at `13fdd90817`) publish the key once and put a 21-byte reference in `SigningPubKey`. Their channel and account `MessageKey` fields stay classical. A counter kept only in memory is lost on restart, so counter state belongs in a locked file written before signing. The validator-keys tool does this: it writes a locked counter file first, and uses the stateless path when that file cannot be trusted. A signature refused because `featureQuantumFalcon` or `featureQuantumShrincs` is off, and a reference to a key that is not published yet (`terNO_PUBLISHED_KEY` or `terNO_PQ_KEY`), are both retried as the same bytes. The publish transaction's name already differs across those branches (`PQKeySet` and `PublicKeySet`); the model does not store the numeric type codes.

## Research question

Discussion #295 §3.18.5 adds post-quantum claim signature support. Does a separate migration policy need to protect already-issued, classical-key, off-ledger claims on existing fixed-destination XRP payment channels when classical claims are disabled? Evaluate settling/reopening first, and compare with pre-cutoff claim anchoring only if delayed settlement has a demonstrated use case.

## Example (XRP, cumulative claim)

Funded 10,000; paid 2,000; genuine cumulative claim 6,000. Without a migration path, a hypothetical hard cutoff can block the remaining 4,000. If valid-looking legacy claims are accepted after classical compromise, a dishonest recipient holding a forged cumulative claim of 10,000 could collect 4,000 beyond genuine entitlement. This is not a demonstrated vulnerability in today's rippled. Funds still go to the fixed destination. Anchoring 6,000 before compromise limits additional payment to 4,000, subject to destination authorization and expiry. Settling the claim before cutoff achieves the same arithmetic result without new state. Anchoring does not confer an extension or guarantee of redemption, and cannot distinguish a forgery already valid before cutoff.

## Next engineering tasks

PR #1's classical PayChan regression on rippled `53ec2bd9` passed in [run 48990891726](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48990891726). The companion PayChan suite on `c9e7eeeb5e` passed in [run 49011570540](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49011570540). Those are observed channel-rule regressions, not a system-wide security guarantee. The Python models do not execute rippled. A migration policy, a cutoff, and maintainer agreement are still open.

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
- https://github.com/XRPLF/rippled (`53ec2bd9` for the classical PayChan patch; `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438` on `xrplf/alphanet-shrincs` for the PQ companion. The Python tests do not run rippled.)
- https://pages.xrpl.foundation/quantum-migration/ (updated 7 December 2026, reviewed 2026-12-12)
- https://github.com/SHRINCS/shrincs-bip (`SHRINCS.md` v0.2.0)

No audit, live testnet, or confirmed maintainer interest is claimed. The Python models do not run rippled. The native PayChan patches are regressions of existing channel rules, not evidence that QSOC is necessary. The original QSOC specification is included for context; this README supersedes any implication that its anchoring feature is already proven necessary.

## Public evidence index

Merged work through [179ca03](https://github.com/erickvaughn/xrpl-qmit/tree/179ca039649299e2bae5b220dfe7859906c1f916). Each linked run passed with zero failures. Native totals include upstream cases and count Beast assertions separately. Python totals refer to one matrix job or the named module. Runs overlap, so do not sum them.

| PR | Scope | Actions run | Observed counts | Limit |
| --- | --- | --- | --- | --- |
| [#1](https://github.com/erickvaughn/xrpl-qmit/pull/1) | Classical PayChan | [48990891726](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48990891726) | 27 / 1,953 baseline, 31 / 2,537 patched | develop 53ec2bd9 only |
| [#2](https://github.com/erickvaughn/xrpl-qmit/pull/2) | Signer lifecycle and algorithm transitions | [49004102865](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49004102865) | 63 Python suite tests | Model only |
| [#3](https://github.com/erickvaughn/xrpl-qmit/pull/3) | Batch key rotation | [49005710890](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49005710890) | 87 Python suite tests | Synthetic keys |
| [#4](https://github.com/erickvaughn/xrpl-qmit/pull/4) | PQ PayChan | [49020864372](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49020864372) | 55 / 3,665 | No retirement policy |
| [#5](https://github.com/erickvaughn/xrpl-qmit/pull/5) | Durable signer state | [49007087177](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49007087177) | 113 Python suite tests | Local synthetic state |
| [#6](https://github.com/erickvaughn/xrpl-qmit/pull/6) | Readiness register | [49008791435](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49008791435) | 10 checker tests plus 113 suite tests | Structure only |
| [#7](https://github.com/erickvaughn/xrpl-qmit/pull/7) | Storage sensitivity | [49014852757](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49014852757) | 10 module tests | Illustrative sizes |
| [#8](https://github.com/erickvaughn/xrpl-qmit/pull/8) | Migration evidence | [49021571549](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49021571549) | 20 module tests | No hash recomputation |
| [#9](https://github.com/erickvaughn/xrpl-qmit/pull/9) | STValidation | [49021486659](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49021486659) | 8 / 235 | Positive round trip only |
| [#10](https://github.com/erickvaughn/xrpl-qmit/pull/10) | Manifest | [49022124602](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49022124602) | 32 / 668 | Fixed master, component only |
| [#11](https://github.com/erickvaughn/xrpl-qmit/pull/11) | ValidatorList | [49155553660](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49155553660) | 39 / 8,761 | Publisher-authorized replacement only |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | MultiSign | [49041974174](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49041974174) | 27 / 1,152 | Selected mixed quorums |

Native pairs are cases / assertions. The PQ suites (#4, #9, #10, #11 and #12) ran separately at [c9e7eeeb5e](https://github.com/XRPLF/rippled/tree/c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438). No result here demonstrates network readiness. See the [readiness register](readiness/README.md) for acceptance requirements.
