# SHRINCS signer requirements on XRPL

**Status:** Defensive requirements derived from a Python model. Not an amendment, not a rippled change, and not evidence of a current mainnet defect. rippled at the pinned commit does not implement SHRINCS.

The model is `shrincs_state_model.py` and `test_shrincs_state.py`. Channel and account-key continuity is `algo_transition_model.py` and `test_algo_transition.py`. Neither file performs cryptography.

## Sources

- [SHRINCS.md](https://github.com/SHRINCS/shrincs-bip) v0.2.0, especially "On Managing State", the size table, and `shrincs_sign`. This specification is written for Bitcoin. It does not mention XRPL `Sequence`, `TicketSequence`, `RegularKey`, `SignerList`, or `PaymentChannel`.
- [XRPLF quantum-migration page](https://pages.xrpl.foundation/quantum-migration/), updated 7 December 2026. AlphaNet moved validator, publisher, and node keys five times without resetting the chain: ML-DSA-44, secp256k1, UOV, secp256k1, Falcon. SHRINCS is described as next, not as a completed move. The page states a 48-byte SHRINCS public key and a 49-byte XRPL key field. It does not assign the prefix byte, and it does not define rules for account keys or existing ledger objects.
- `XRPLF/rippled` `xrplf/alphanet-shrincs` at `c9e7eeeb5e`. The 49-byte field is header `0xF7` plus the 48-byte key. Account keys use structure `0x00 0x1F` (32 stateful signatures). Validator signing keys use `0x00 0x00` (no stateful signature). Verification of a SHRINCS signature is on the SHA512-Half of the message. xrpld holds no counter and signs only the stateless path. `featureQuantumShrincs` gates acceptance. `falconGatesSignature` and `shrincsGatesSignature` are the test names for the same retry shape on the Falcon and SHRINCS branches: a signature refused while the amendment is off is submitted again, as the same bytes, once the amendment is on.
- `XRPLF/rippled` `xrplf/falcon` at `f8b9b53bea`. A Falcon-512 public key is 897 bytes with header `0x09`. The signature xrpld accepts is the 666-byte padded form. The compressed form is rejected so one signature cannot be rewritten into another transaction id. `verify` passes the message through. `featureQuantumFalcon` gates acceptance.
- Client SDK counter handling: not reviewed in this note.
- `XRPLF/rippled` `xrplf/alphanet-shrincs-validator-keys`, `src/tools/validator-keys/ShrincsState.h`. The counter file is locked, written, and synced before the signature. A missing, mismatched, or locked file yields the stateless path.
- PR #8815 (`xrplf/quantum`) and `xrplf/alphanet-shrincs` publish a key with `PQKeySet` into a `PQPublicKey` entry. PR #8825 at `13fdd90817` has already renamed those `PublicKeySet` and `PublishedKey`. The model records the names and does not record the numeric type codes, which are not stable across those trees. A missing published key is `terNO_PUBLISHED_KEY` on #8825 and `terNO_PQ_KEY` on `alphanet-shrincs`. The message text on both is that the referenced key is not in the ledger. The same signed blob applies after the key is published. Sequence does not move on the miss.
- `XRPLF/rippled` `53ec2bd9d3279ec8a7704c1c4350f1439be11ac6`, `publicKeyType` in `src/libxrpl/protocol/PublicKey.cpp`. A key type is returned only for a 33-byte slice (`0xED` for Ed25519, or a compressed secp256k1 prefix). Any other length returns no type.
- XRPL transaction results and `TicketCreate` at that same commit. `tes` and `tec` are included and consume a sequence or a ticket. `tem`, `tef`, and `ter` are not included. `LastLedgerSequence` expiry leaves the transaction out of the ledger. A fee-bumped replacement uses the same sequence and a higher fee; only the replacement is included. `TicketCreate` numbers tickets at `Sequence+1` onward and then sets `Sequence` to `Sequence+1+TicketCount`. A transaction that spends a ticket carries `Sequence` 0.

## What this note does not claim

- It does not claim SHRINCS.md requires any XRPL protocol change.
- It does not claim AlphaNet rotated account `RegularKey` values, signer lists, or payment-channel keys. The five moves are used here only as a no-reset sequence of algorithm labels.
- It does not claim a verifier can detect counter reuse. SHRINCS.md says verification cannot. The model's `audit()` sees reuse only because it keeps the signer's own record.
- It does not describe how to forge a signature from a reused counter. SHRINCS.md states that signing two different messages with one counter can enable forgery. That is the reason for the rules below.

## Signer requirements

These follow SHRINCS.md v0.2.0. "Counter" means the off-ledger count of stateful FXMSS signatures already issued for one key pair.

1. The counter increases by one for each stateful signature and must not decrease.
2. The same counter must not sign two different messages. Skipping a counter is safe. Reusing one is not.
3. Before computing a stateful signature, write the next counter to durable storage. If this signature uses the last slot the signer supports, write an exhaustion mark before computing it. Later signatures then take the stateless path.
4. Do not restore a counter from a backup, a seed, or an export. A static seed does not contain the counter.
5. Do not sign statefully from two devices or two processes that hold the same key. An in-process lock is not enough: the second process loads the stored counter and does not see the lock.
6. If the counter is missing, rolled back, or otherwise uncertain, refuse the stateful path. Sign only with the stateless path. The public key stays the same 48 bytes.
7. The stateless path is SLH-DSA with the parameter set in SHRINCS.md: 5,777-byte signatures and a budget of 2^40. The stateful path is 548 to 4,619 bytes, depending on tree shape and counter. This model checks those bounds. It does not build the bytes.
8. Unbalanced trees in the spec's tables have stateful budgets of 32 (UXMSS depth 31) and 256 (UXMSS depth 255). After that many stateful signatures, further stateful signing stops and the stateless path is used under the same public key. Smaller budgets in the unit tests are the same rule on a shorter range, not extra parameter sets.

The ledger must not be treated as the store for this counter. The model ledger has no counter field.

## Why an XRPL sequence is not the counter

A correct signer advances its own counter once per stateful signature, including signatures for transactions that never enter a ledger. Binding the counter to account `Sequence` only avoids reuse in a narrow case: one key, one account, no tickets, no off-ledger claims, and every attempt included (`tes` or `tec`). These cases break that binding. Each one is a unit test.

| Case | What the ledger does | What a sequence-valued counter does |
| --- | --- | --- |
| `tem`, `tef`, or `ter` | Sequence unchanged. A new transaction body can use it. | Two messages, one counter. |
| `LastLedgerSequence` expiry | Transaction not included. Sequence unchanged. | The retry collides with the expired attempt. |
| Fee bump | Same sequence, higher fee, different body. One sequence consumed. | The discarded attempt and the replacement collide. |
| `tec` | Included. Sequence or ticket consumed. Fee claimed. | Not a reuse by itself. Do not group `tec` with `tem` / `tef` / `ter`. |
| Seed or backup restore | Ledger sequence is unchanged by the restore. | A restored counter of 0 collides with counters already used. The required response is the stateless path, not another stateful signature. |
| Two devices | No ledger field records the lock. | Both can emit counter N for different messages. |
| Shared `RegularKey` or `SignerList` entry | Each account has its own sequence. | Two accounts at the same sequence, one key, two messages. |
| `PaymentChannelClaim` authorization | Not a transaction. Source sequence does not move. The channel public key is not the account regular key. | Two claim authorizations see one sequence. |
| Ticket | Transaction `Sequence` is 0. A `tem` retry keeps the ticket. Two accounts can both have ticket 11. | Every such signature naively uses one counter value, or the same ticket number on two accounts. |

`tes` on a single account does consume sequence, so two successful payments get two different sequence numbers. That coincidence is not a counter. The next off-ledger claim, ticket, or failed attempt reuses one.

## Fallback and retirement

- **Budget exhausted.** Record exhaustion before the last stateful signature. After the budget, only the stateless path signs. The 48-byte public key does not change. On `xrplf/alphanet-shrincs` the inline field is 49 bytes, header `0xF7`. rippled at the pin `53ec2bd9` does not accept that length. An account key on that branch has 32 stateful signatures (`0x00 0x1F`). A validator signing key has none (`0x00 0x00`).
- **Uncertain state.** Spec rule: stateful signing is refused; stateless signing under the same key remains available. Retirement is allowed in the model if the operator will not use the secret again. The spec does not require retirement for uncertainty.
- **Compromised secret.** Both paths use the same secret, so the model refuses both until the key is retired and a new public key is created. A verifier that only checks a signature against a public key still accepts a well-formed signature from before the compromise, and would accept a later signature from anyone who holds the secret. Retirement changes what the honest signer will produce. It does not make the old public key fail verification, and it does not by itself change a payment channel's stored key.

## Where the counter lives

A signer that keeps the counter only in process memory loses it on restart, in a serverless invocation, or on a second device, so the next stateful signature can reuse a counter. A verifier cannot detect this. Store the counter durably, under an exclusive lock, before each stateful signature.

A file-backed design does this. In `validator-keys` on `xrplf/alphanet-shrincs-validator-keys`, each key has one file. An exclusive lock is held from the read through the signature. The next counter is written and synced before signing, and the exhausted flag is synced before the last counter is used. If the file is missing, holds another key or tree, fails its checksum, is already exhausted, is locked by another process, or cannot be written, the tool returns no counter and the signature is stateless. Creating the file again is refused, so key generation does not reset a counter.

The model records the file-backed design. It matches the requirements above.

## Two ways upstream branches carry a key

These are observations of the branches named above, not rules of the pinned commit and not an amendment proposal.

**Inline.** Falcon and SHRINCS put the public key on the signature. Falcon is 897 bytes, header `0x09`, and signs the raw message. SHRINCS is 49 bytes, header `0xF7`, and signs the SHA512-Half. Both are accepted, when their amendment is on, in `SigningPubKey`, `PaymentChannelCreate` and `PaymentChannelClaim` `sfPublicKey`, `AccountSet` `sfMessageKey`, multisig, Batch, and `LoanSet`. A Falcon signature must be the 666-byte padded form.

**Published once.** Dilithium and UOV publish `0xF0`, a type byte, and the public key. The type byte is not given a number here. The signature carries a 21-byte account reference, `0xF1` and the 20-byte key id, in `SigningPubKey`. `SetRegularKey` and `SignerList` store that 20-byte key id. `PaymentChannel` `sfPublicKey` and `AccountSet` `sfMessageKey` stay classical: a published-once key is not installed there.

`PQKeySet` / `PQPublicKey` and `PublicKeySet` / `PublishedKey` are the same idea under two names. The model keeps the names so the drift is visible, and it does not store the integer transaction or ledger type codes.

## Amendment off, and a key that is not published yet

`falconGatesSignature` and `shrincsGatesSignature` describe one retry. A transaction signed with Falcon or SHRINCS while `featureQuantumFalcon` or `featureQuantumShrincs` is off fails the local signature check. That failure is not stored as a bad signature. The same signed bytes apply once the amendment is enabled. Sequence moves only on that success.

A transaction whose signature names a published key that is not in the ledger returns `terNO_PUBLISHED_KEY` on #8825, or `terNO_PQ_KEY` on `alphanet-shrincs`. That result is a retry: the sequence stays, and the signature is not cached as bad. After the key is published, the same blob applies.

## Account keys and existing channels

`RegularKey` and `SignerList` entries store account ids, not the raw 33-byte or 49-byte key field. `PayChannel.sfPublicKey` stores the claim public key from channel creation.

At the pinned commit, `publicKeyType` accepts a key only when it is 33 bytes and uses an Ed25519 or compressed secp256k1 prefix. A 49-byte SHRINCS field does not pass. The model records that rejection and leaves the account and the channel as they were. Rejecting a key does not reset the ledger index. The inline and published-once rules above are a separate snapshot of the PQ branches. They do not change what `53ec2bd9` accepts.

Creating a channel stores the claim key from that creation. A later `RegularKey` or `SignerList` change does not rewrite it. On the PQ branches an inline Falcon or SHRINCS key can be that creation key. A published-once Dilithium or UOV key cannot. The native PayChan regression already exercises the classical case for one regular-key rotation (secp256k1 and Ed25519). This branch does not change that patch.

A candidate retire policy, which is not rippled and not an amendment, marks the channel so the creation key no longer authorizes a new claim after the source account's signing keys actually change. A rejected encoding is not a change, so it does not retire the channel. The channel object remains either way. Another account's channel is left alone. Resetting the chain would drop channels; the five-move analogy does not reset.

The native patch's `Env::close()` calls stay as they are. Ledger close reapplies the open ledger in salted account order (`CanonicalTXSet`). The Python ledger applies one named result at a time and does not reproduce that order.

## Still untested

No FXMSS or SLH-DSA implementation, no signature bytes, no execution of the PQ branches, and no testnet. The native PayChan patch was not rebuilt for this note. The file-backed counter design is a model, not a patch to any program.
