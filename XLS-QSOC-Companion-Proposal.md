# Quantum-Safe Obligation Continuity (QSOC): Research Draft

**Status:** Unofficial community proposal for discussion; no XLS number assigned  
**Revision:** 0.1, 2026-12-11  
**Contributor:** Erick Vaughn (@erickvaughn)  
**Scope:** Exploratory migration policy; companion research for XRPL Standards Discussion #295
**Dependencies:** A deployed post-quantum authorization mechanism, an agreed legacy-signature cutoff, and secure validator authentication. No specific PQ signature algorithm is required by this proposal.

## Abstract

This proposal addresses outstanding ledger obligations whose authorization can survive an account-key rotation. One candidate approach is a narrowly scoped transition for fixed-destination XRP payment channels: a destination may register an existing valid classical claim before an agreed cutoff, converting the claim's cumulative amount into an authenticated ledger-state ceiling without immediately paying it. After cutoff, the registered amount can be redeemed only under the applicable quantum-resistant account authorization and existing channel conditions; fresh classical claims cannot increase the ceiling. The proposed engineering contribution is a reproducible authorization-surface inventory and migration regression suite; whether anchoring warrants a protocol change remains unresolved. Existing work on post-quantum signature algorithms supplies the cryptographic primitives; this proposal addresses the semantics of retiring them safely in a live financial network.

## 1. Evidence and scope

Discussion #295 includes PQ signatures for payment-channel claims. The XRPL Foundation has demonstrated experimental network-key migration and Ripple's roadmap includes a hard classical-signature cutoff, recovery research and hybrid signing. None of these sources, as reviewed on 2026-12-11, specifies the particular pre-cutoff claim-ceiling mechanism proposed here. This is an observed public specification gap, not a claim of globally original research or knowledge of private development.

Current fixed-destination XRP `PayChannel` objects store a channel-specific `PublicKey`, funded `Amount`, and cumulative delivered `Balance`. `PaymentChannelClaim` may use a separately signed off-ledger claim. The existing key is set at creation. A source account's new regular key does not replace this object key. Supporting a new key type for newly created channels does not, by itself, settle the transition for existing classical-key channels.

The candidate anchoring semantics are limited to fixed-destination XRP channels. Token channels, destinationless channels, bridge attestations, escrows, delegated rights, and other objects are outside its executable scope and need separate semantics. No changes to the signature primitives, consensus quorum, account-address scheme, or dormant-account recovery are proposed here.

## 2. Candidate semantics

Terms MUST, MUST NOT, and MAY express proposed requirements; identifiers are placeholders. `C` is the first ledger index in which classical claim registration and redemption relying on a fresh classical signature are prohibited. It must be fixed by consensus and established before a credible compromise. All registration requires a validated ledger index strictly less than C; an off-ledger timestamp is not evidence. No private or retroactive exception is permitted.

### 2.1 State and eligibility

For each supported legacy channel define `F = Amount`, `B = Balance`, and optional `A = LegacyClaimCeiling` (cumulative integer drops). `A` is stored directly in the existing channel entry, not a new freely transferable asset. The channel ID and fixed destination already bind the state to the obligation. Where present, `0 < A <= F`; B may exceed A if the source independently pays the destination. A new registration must have `A_new > max(B, A_old or 0)`. The incremental amount redeemable solely from the anchor is `max(0, A-B)`; total channel liability remains bounded by F. No registration changes F, B, ownership, or expiration. Ordinary transaction fees still apply.

`LegacyClaimRegister` (candidate name) MUST be a destination-authorized transaction, accepted only before C. It MUST identify an existing, unexpired, fixed-destination XRP channel using a classical claim key. It MUST carry a valid claim under that channel's current stored key, exact channel identifier and cumulative authorized amount under existing canonical claim encoding. It MUST enforce the monotonic and funded-amount bounds above. Registration MUST be rejected if the account or channel is ineligible, the claim is malformed, or the signature does not verify. Destination authorization MUST obey the current account rules (including any already migrated policy). Registration MUST NOT clear expiration, extend settle delay, create a channel, fund it, change either party, or dispense channel XRP. Existing deposit restrictions are still checked at actual settlement. Registration of a claim larger than currently funded value is deliberately unsupported; settle or fund before registration as appropriate.

### 2.2 Cutoff and post-cutoff redemption

At C, fresh legacy claim verification MUST cease for all claim-dependent value movements, including nested transaction paths. No bulk channel-state mutation is necessary: the validated ledger index and per-channel field determine the rule. For a legacy channel, `LegacyClaimRedeem` (candidate name, potentially a new mode of `PaymentChannelClaim`) MUST use a quantum-resistant destination transaction, an existing nonexpired channel and an existing ceiling. The requested cumulative delivered balance `B_new` MUST satisfy `B < B_new <= min(A,F)`. It MUST credit only the original destination by `B_new-B`, then atomically set B to B_new. No classical signature is accepted as evidence of new authority. Ordinary destination eligibility, deposit rules, fees and claim timing remain applicable. DepositAuth does not block a destination-submitted claim; source-submitted payments require preauthorization when DepositAuth is enabled. The model abstracts this distinction for separate source and destination accounts; credential lookup and amendment-specific behavior remain native-test work. Duplicate or decreasing cumulative requests MUST fail without changing channel state (normal failed-transaction fee rules may still apply). The ceiling cannot be increased after cutoff, including by a forged claim with an alleged earlier timestamp.

The source may still use its valid quantum-resistant account authority for an ordinary voluntary payment to the fixed destination, subject to existing rules. This does not expand the ceiling. A source may not fund or renew a legacy-key channel after C under this candidate profile; open a PQ-native channel instead. Existing expiration, close requests, immutable CancelAfter, settlement delay, and residual refunds remain governed by existing channel rules. Destination may close voluntarily using valid PQ authorization, including relinquishing unused claims, as under existing rules. Expired channels return unspent funds only to their original source; a frozen source can receive its refund but cannot spend it by classical authority. Automatic expiry cleanup by a validly authorized third party remains possible under existing rules. The anchor does not confer an expiry extension or guaranteed redemption. If the destination has not migrated by expiry, it may lose the redemption opportunity; wallets must warn about this. There is no migration-specific confiscation or burn of channel funds.

### 2.3 Security invariants and limits

- Conservation: excluding ordinary transaction fees, `funded = delivered + remaining` and closure allocates remaining funds only according to existing source refund rules.
- Non-escalation: after C, no legacy claim, however convincing, increases the authorized cumulative ceiling.
- Recipient immutability: anchor redemption cannot change the destination or create a new transferable right.
- Replay resistance: cumulative balance advances monotonically; the transaction's normal sequence/ticket and network rules still apply.
- No authority restoration: registering a claim does not reactivate the owner's legacy signing keys.
- Pre-compromise assumption: the legacy key and ledger consensus must remain secure until the last accepted registration. A claim forged before C is indistinguishable from a legitimate claim. An emergency early cutoff can strand unregistered claims. No protocol can recover authenticity from a timestamp alone.
- Historical trust: the ceiling is authenticated by the validated ledger state, not a post-cutoff classical signature. Independent sync must rely on the upgraded network's authenticated state under its documented trust model.

### 2.4 Example (illustrative XRP amounts)

A channel is funded with 10,000 XRP, has delivered 2,000 XRP and has a genuine off-ledger claim for a cumulative 6,000 XRP. Before C the destination registers 6,000 XRP. At cutoff the anchor permits at most another 4,000 XRP to the destination. A newly forged cumulative claim for 10,000 XRP cannot raise that limit. If the destination receives the full anchored amount before expiry and the channel then closes, 4,000 XRP is refunded to the source (excluding ordinary fees). In production all arithmetic uses drops, not floating-point XRP amounts.

## 3. Alternative and decision criterion

The simpler alternative is to redeem all outstanding classical claims and close channels before C, then reopen PQ channels. This already settles claims, requires no new state field, and should be the default if feasible. The anchor adds value only where users demonstrably need to preserve delayed settlement, or want to migrate authorization without immediate movement of funds. It requires an on-ledger transaction per affected channel, public disclosure of the ceiling, wallet changes, and extra protocol complexity. It does not save the transaction count for a one-time settlement. If ecosystem operators identify no meaningful delayed-settlement use case, drop the anchor amendment and retain the migration inventory, close-and-reopen tooling and regression tests as the contribution. Do not deploy complexity for novelty alone.

## 4. Proposed authorization-surface inventory

Create a versioned machine-readable inventory keyed by rippled release/commit and enabled amendment set. For every value-moving or authority-changing path record its transaction/ledger-object types, credentials, indirect or nested entry points, applicable migration action (rotate, settle, expire, preserve pre-authorized right, or disable), and test IDs. Unknown paths are reported as UNCLASSIFIED, never silently safe. Initial rows: PayChannel claim key; source/destination close; escrow conditions and fixed beneficiary; Checks; open offers and AMM positions; signer lists; delegated permissions; Batch inner operations; bridge witness attestations where enabled; validator manifests and list publishers. These rows are investigation items, not findings of vulnerabilities. An independent review must distinguish cryptographic authorization from existing ledger-authorized rights (for example, a third-party escrow finish does not automatically become insecure because an account is frozen). Publish a scanner for pinned validated ledger snapshots with aggregate counts, amounts, limitations and reproducible inputs; avoid double-counting assets, and label off-ledger claims unobservable. Never infer that a channel is safe solely because its owner account has rotated. The inventory is a release test artifact, not an additional on-ledger consensus oracle.

## 5. Tests and activation blockers

An executable Python state model accompanies this draft. It is not rippled, has no cryptographic verifier, and uses a boolean oracle for authorization outcomes. It tests the arithmetic and candidate state transitions only. A real implementation MUST additionally cover canonical encoding, malformed signatures, preflight/preclaim/apply, destination account policy, fee and reserve accounting, deposit authorization, expiration boundary and close/refund paths, funding and renew behavior, source-authorized payments, Batch, amendment interaction and ledger serialization. Resolve feature compatibility, owner reserve and storage charges, error codes, transaction field codes, and consensus exact cutoff semantics before any activation. Run real C++ tests on a pinned rippled commit and test-network rehearsals including forged-signature simulation. Benchmark registration surge and channel state overhead; publish baseline and resulting resource usage. No security audit or mainnet measurement is claimed.

## 6. Proposed contribution sequence

1. Ask maintainers of #295 if a legacy-channel cutoff policy already exists publicly or privately and whether this gap is useful. Ask whether close-and-reopen meets their requirements.
2. Submit the state model and test matrix as a small reviewable artifact; volunteer to maintain the authorization inventory and migration tests under maintainer guidance.
3. With developer agreement, pin a rippled commit and implement regression tests covering legacy channels at cutoff, then assess a minimal amendment or tooling-only path based on evidence.
4. Publish test-network findings and revise the spec with reviewers. Request an XLS number only if a protocol change is warranted. Participation and acceptance are not guaranteed.

## References

- [Post-Quantum Signatures, Discussion #295](https://github.com/XRPLF/XRPL-Standards/discussions/295)
- [Ripple post-quantum roadmap](https://ripple.com/insights/post-quantum-readiness-on-the-xrp-ledger/)
- [XRPLF algorithm and migration experiments](https://pages.xrpl.foundation/quantum-migration/)
- [PayChannel ledger entry](https://xrpl.org/docs/references/protocol/ledger-data/ledger-entry-types/paychannel)
- [Deposit Authorization](https://xrpl.org/docs/concepts/accounts/depositauth)
- [PaymentChannelClaim](https://xrpl.org/docs/references/protocol/transactions/types/paymentchannelclaim)
- [XLS contribution process](https://xls.xrpl.org/contribute.html)

License: ISC, as provided in the repository LICENSE file. Any future formal XLS submission must separately satisfy the upstream standards process and licensing requirements.
