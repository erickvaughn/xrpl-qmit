# QMIT Batch rotation model

Independent model-level review of the [XRPLF one-key/one-transaction demonstration](https://pages.xrpl.foundation/quantum-key-rotation/), not a new signature algorithm, a native rippled test, or a claim of quantum resistance.

## Baseline and boundaries

The Foundation's current demonstration disables the master key with a separate master-authorized AccountSet, then signs each Batch with the current RegularKey. Use tfIndependent with SetRegularKey first and the intended work second. A failed payment then need not undo rotation; a failed outer Batch or a failed rotation can still leave a disclosed key active. Check validated inner results and the actual RegularKey, not only the outer tesSUCCESS. The earlier all-or-nothing variant is modeled for comparison.

This is one account with consecutive sequences, no tickets, multisig, delegates, actual signatures, reserve calculations, consensus ordering, or actual quantum timing. Result classes and fees are abstracted; non-included collapses several distinct engine outcomes. The model assumes a signed Batch has been publicly exposed, and does not simulate an attack, network, or mempool. The independent channel key is modeled solely as an authorization identifier, not as evidence of actual claim eligibility. No changes to native files or tests.

## Invariants

| ID | Expected property |
| --- | --- |
| B01 | Master disable requires standalone master authorization and a replacement signing method. |
| B02 | A submitted current signing key is exposed until validated retirement; unsuccessful submission does not erase exposure. |
| B03 | Rotation-first independent Batch can preserve key retirement despite work failure. |
| B04 | All-or-nothing failure may roll back rotation; outer or rotation failure may leave old authority active. |
| B05 | Work-first non-included results may block the later consecutive sequence. |
| B06 | Outer success alone does not establish rotation success. |
| B07 | Existing channel public key stays fixed; if reused as account key, it was public before signing the Batch. |
| B08 | Wallet must durably retain the candidate key before submission and reconcile to validated state. |
| B09 | Pending, stale, uncoordinated or incomplete backup states block normal signing. |
| B10 | Failed rotation with exposed current authority enters explicit recovery, not silent reuse. |

## Run

```sh
python -m unittest -v test_batch_rotation
```

Tests use synthetic identifiers only. Device coordination, durable storage, terminal-state proof and signature validity are assumptions, not implemented protections. The model's candidate freshness check is a wallet policy, not an XRPL consensus restriction. Recovery after failed rotation is deliberately out of scope; automatic signing is blocked and a secure recovery policy is needed. Master re-enablement, alternate signers, and other authorization paths must be independently reviewed before applying this model's conclusions to any actual wallet.

## Next native work

Pin an upstream revision and feature set; test outer fee and exact sequence effects; compare the actual inner results in both Batch modes; test standalone vs inner AccountSet and check PayChannel.sfPublicKey before and after rotation. Review the wallet's transaction journal and crash consistency separately. Obtain maintainer feedback before claiming that a particular failure is a defect.

## Sources

- [XRPLF demonstration](https://pages.xrpl.foundation/quantum-key-rotation/)
- [Batch transaction semantics](https://xrpl.org/docs/references/protocol/transactions/types/batch)
- [AccountSet](https://xrpl.org/docs/references/protocol/transactions/types/accountset)
- [PayChannel ledger object](https://xrpl.org/docs/references/protocol/ledger-data/ledger-entry-types/paychannel)
