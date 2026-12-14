# AlphaNet source comparison for the native regression suites

Compare [the original revision](https://github.com/XRPLF/rippled/tree/c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438) with [the December 13 AlphaNet reference](https://github.com/XRPLF/rippled/tree/5f17c293ab9a84bf7057388e1e1af7321a7593e3). These are two source snapshots. A version suffix alone cannot establish binary identity, amendment activation or network behavior.

All four QMIT patches at dd45cfa applied together to the second revision and passed git diff --check. Keep the original counts attached to their original pin. The second revision requires a test-only compatibility change for the full test build. See the observed runs below. No acceptance criterion changes here.

## Source changes and implications

Paths below are relative to the second revision. Reproduce with `git diff c9e7eeeb5e 5f17c29 -- <path>` in a checkout containing both commits.

| Area | Source observation | Consequence for QMIT |
| --- | --- | --- |
| Key roles | include/xrpl/protocol/KeyType.h adds Sphincs and MLDSA65 alongside a P256 path. src/libxrpl/tx/apply.cpp lines 357-369 checks separate QuantumSphincs and QuantumMLDSA65 gates. | #12 retains its original families. Add dedicated mixed signatures for both newer PQ families. Do not infer validator support from account success. |
| Validator keys | src/libxrpl/server/Manifest.cpp lines 84 and 219-230 excludes MLDSA65 in key parsing and gates Sphincs. include/xrpl/protocol/STValidation.h and src/libxrpl/protocol/STValidation.cpp extend validation handling to Sphincs. | #9 remains a SHRINCS positive control. #10 needs a rebuild against revised manifest predicates. Neither tests the new validator roles comprehensively. |
| SignerList and multisigning | src/libxrpl/tx/transactors/account/SignerListSet.cpp adds Firewall-gated counterparty signature handling. src/libxrpl/tx/Transactor.cpp also checks P256 for individual signers under Passkey. The upstream MultiSign_test.cpp is unchanged. | #12 should still exercise ordinary weighted quorum. Recheck rejection codes, fees and feature combinations. #4 also installs signer lists. |
| Regular keys | src/libxrpl/tx/transactors/account/SetRegularKey.cpp adds the same counterparty feature and preflight checks. Even the base fee waiver path now calls calculateCounterpartyFee. | #4 rotates without a counterparty signature. Recheck its fee and balance expectations. No Firewall coverage claimed. |
| Fee calculation | src/libxrpl/tx/Transactor.cpp lines 570-584 and 1640-1655 count ordinary and sponsor signers and define the separate counterparty charge. Both account setters add that charge. | For ordinary unsponsored payments with N signers use (1 + N) base units. #12 does not measure load pricing or sponsored fees. |
| Key publication | Not exercised by this suite. | Retain #4's UOV role limits. No new publication or end-to-end UOV lifecycle evidence follows from this comparison. |
| Claims | include/xrpl/protocol/PayChan.h adds token amount serialization alongside the native drops layout. The upstream PayChan suite changed. | #4 still targets XRP and independent claims. Check case names and original assertions separately from upstream totals. |

## Reproduction boundary

CMake, Conan inputs and cryptographic dependencies changed. Preserve build logs, actual source SHA, applied diff and separate Beast summaries. Any failure to configure or compile leaves execution unverified. A passing local ruleset does not establish the enabled amendment set at any particular ledger.

## Verified executions at the second revision

[Run 49171862893](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49171862893/job/151264276815) compiled all four patches together. The archived diff contains only test paths. Both this job and the separate mixed-signing job add the missing ReadView::pred override in src/test/overlay/UOVPeerGate_test.cpp. It forwards to the wrapped view. Both export the bundled Lether recipe with the original lockfile.

| Suite | Earlier cases / assertions | New cases / assertions | Matching QMIT labels |
| --- | --- | --- | --- |
| PayChan | 55 / 3665 | 86 / 5374 | 25 |
| STValidation | 8 / 235 | 8 / 235 | 1 |
| Manifest | 32 / 668 | 32 / 671 | 1 |
| MultiSign | 27 / 1152 | 27 / 1152 | 5 |

All 32 labels appeared once. Zero failures. Additional upstream cases and assertions do not increase the QMIT scenario count.

[Separate run 49171864079](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49171864079/job/151264280412) exercised a four-family signer list with 26 suite cases, 952 assertions and zero failures. This overlaps the MultiSign suite above. Keep the totals separate. Neither run measures a live network.
