# Durable signer-state reference adapter

Status: offline defensive reference code for local process and crash testing. It performs no cryptographic signing and is not production wallet software. No upstream vulnerability details or reproduction are included.

## Design

- Stateless dispatch is the default. Stateful dispatch is opt-in and requires established key health plus an external continuity attestation.
- A protected, canonical authority directory stores a single key's next slot in SQLite. A stable POSIX file lock serializes cooperating processes through the signing callback. Lock failure refuses signing rather than creating a replacement lock or attempting an uncoordinated fallback.
- A transaction with synchronous=FULL commits the next slot before the callback begins. The terminal next value records exhaustion before the last usable signature. If signing fails or a process exits after reservation, the slot is burned. No callback is retried automatically.
- Missing, unreadable, mismatched, invalid or exhausted database state yields stateless dispatch under the existing lock. Missing lock or uncertain key health refuses dispatch. Seed restore must use the stateless-only policy unless a trusted authority can establish continuity.
- Key health and continuity are separate: uncertain counter state can permit stateless signing for an otherwise healthy key; a suspected compromised secret requires retirement and recovery, not merely a different signature mode.

## Trust and limitations (critical)

A SQLite transaction, filesystem permissions and flock do **not** provide rollback resistance, multi-device coordination or hardware key protection by themselves. A snapshot or cloned directory can defeat a purely local counter. The boolean attestation parameters are explicit placeholders for a trusted external control, not a mechanism for verifying continuity. Never set them solely because a database exists or passes a checksum. Treat uncertain continuity as disabling stateful signing unless continuity can be established by a genuinely protected monotonic authority. A deployment must prevent stale copies, lock inode replacement, directory restore, direct database changes, parallel uncoordinated signers, and export of reserved slots. Provisioning is only for an independently established fresh key, never for recovering an existing key; separate directories are not a global uniqueness registry.

Use only synchronous trusted callbacks; the adapter cannot enforce that a callback uses a slot only once or even signs with the supplied key. A deployment must bind signing, slot reservation, and policy to the actual protected key. The separate stateless-only API assumes every key copy follows that policy. It is not a bypass for a busy lock. The prototype does not implement a stateless signature budget, a hardware security module, attestation verification, durable retirement, symlink/path trust, distributed consensus, power-loss testing, FXMSS, or SLH-DSA. No real secrets or network transactions are used. Do not deploy this code to protect funds.

## Reproduce

Linux/POSIX, Python 3.10+, standard library:

```sh
python -m unittest -v test_durable_signer_state
```

Tests exercise actual local SQLite state, committed-before-callback ordering, process death, cross-process lock refusal, exhaustion, callback failure and fail-closed policy decisions using synthetic keys. They do not establish cryptographic security or protection against physical power loss, rollback or a hostile operator. The process exit test kills a worker after a confirmed commit, not during SQLite's commit protocol. Fault-injection tests separately cover a failure before commit, a successful commit whose acknowledgement is lost, a busy database writer, and a failed callback at the last reserved slot. These tests verify conservative handling of the observed outcome; they do not reproduce physical storage failures or prove durability on every filesystem. Reentrant signing is also refused while the lock is held.

## Integration gate

For a real wallet, prefer stateless-by-default. Enable stateful signing only behind a protected, non-clonable monotonic authority or an equivalent reviewed mechanism that satisfies the scheme's state requirements. Review the production integration with the cryptography maintainers and independently test backup restore, storage failure, crash points and multi-device behavior. No native XRPL code is modified here.

Reference: [SHRINCS specification, On Managing State](https://github.com/SHRINCS/shrincs-bip/blob/main/SHRINCS.md#on-managing-state).
