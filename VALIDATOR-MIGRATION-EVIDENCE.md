# Validator migration and historical evidence

**Status: structural evidence tooling and proposed native test plan, not a consensus proof or production security assessment.**

## Public baseline

The [XRPL Foundation's migration timeline](https://pages.xrpl.foundation/quantum-migration/) records staged AlphaNet rotations from classical keys to ML-DSA-44, back to secp256k1, to UOV, back to secp256k1, and to Falcon. The Foundation also retained a [December 5 UOV drill capture](https://pages.xrpl.foundation/quantum-migration/uov-drill-2026-12-05.json). Its reported quorum is five and its recorded ledger samples are sparse. This is public, operator-reported evidence, not independently reproduced consensus behavior.

Two source records are transcribed into a regression fixture in `test_migration_evidence.py`: indices 847641 and 847677. They are separated by 35 unsampled ledger indices, so there is no direct parent link to verify between them. The full capture is not bundled.

## Offline structural checker

```sh
python migration_evidence.py /path/to/uov-drill-2026-12-05.json
python migration_evidence.py /path/to/first-capture.json --compare /path/to/second-capture.json
python -m unittest -v test_migration_evidence
```

The first command checks UInt32 ledger index consistency, strict JSON syntax (including duplicate keys and non-finite constants), hash-field syntax, close-time ordering, adjacent parent links when both records exist, and explicitly counts missing indices. The comparison checks ledger, parent, account-state and transaction hash values and normalized close times at overlapping indices. It reports conflict, matching overlap or no overlap; a matching-record count is not a count of individual fields. Input SHA-256 identifies the precise file used. The checker accepts offline JSON only; it does not connect to nodes. Capture metadata such as quorum is type-checked and reported but not authenticated. Missing quorum is permitted.

A gap is missing **evidence**, not proof of a ledger reset or missing ledgers on the network. A matching pair of observations is not proof of independent provenance. An empty overlap provides no corroboration; the CLI reports it explicitly without treating a lack of overlap as a structural error. A mismatch needs investigation, including whether the two captures refer to the same network and validated ledger. The tool does not recompute ledger hashes, verify Merkle proofs, decode manifests or check validator signatures. It does not inspect the transaction payloads embedded in the source capture, even when transaction hashes are present. The full public file must be downloaded separately; the test fixture is a deliberately limited excerpt.

## Candidate native and operational verification plan

Use a pinned implementation, feature configuration and isolated synthetic environment. Agree on the network topology and operator thresholds before execution. Reuse existing native tests and official drill tooling rather than duplicating their coverage. A validator signing-key rotation under the same master identity is distinct from replacing a master identity in a trusted list, and publisher key rotation is distinct from either.

| QMIT criterion | Proposed verification | Required evidence beyond this checker |
| --- | --- | --- |
| CONS-01 | Confirm supported manifest sequence progression, signing-key replacement, and explicitly authorized publisher/master identity migration. | Pinned manifest and validator-list fixtures, native results, and observed trust mappings. |
| CONS-02 | Rehearse staggered upgrades with a planned topology; observe consistent validated-ledger identity and recovery against agreed liveness thresholds. | Independently collected node records, consensus instrumentation and operator review. |
| CONS-03 | Exercise native rejection of stale, revoked or otherwise unauthorized validator/publisher credentials under the approved feature rules. | Native positive/negative fixtures and exact observed outcomes. |
| CONS-04 | Verify planned restart, trusted-list refresh, backup recovery and operational stop conditions. | Isolated deployment rehearsal and recovery logs. |
| HIST-01 | Compare common validated-ledger indices, then independently reconstruct or verify the relevant history and trust checkpoints. | Full headers and state/transaction proofs, provenance, and native hash verification. |
| HIST-02 | Specify historical verification and trust-bootstrap rules before retiring classical algorithms. | Maintainer-agreed policy and representative replay fixtures. |
| HIST-03 | Check serialized headers, transaction encodings and hash results across supported versions. | Canonical binary test vectors and independent implementation results. |
| HIST-04 | Record source revisions, capture hashes, topology, feature configuration and reviewer decisions. | Independently reproduced evidence and review. |

Sources for protocol distinctions: [validator list format](https://xrpl.org/docs/references/http-websocket-apis/peer-port-methods/validator-list), [validator configuration and key management](https://xrpl.org/docs/infrastructure/configuration/server-modes/run-xrpld-as-a-validator), and [validator status and quorum fields](https://xrpl.org/docs/references/http-websocket-apis/admin-api-methods/status-and-debugging-methods/validators).

No readiness register entry is promoted by this PR. The next step is to map these proposed cases to existing native suites at an agreed upstream commit and identify narrowly scoped coverage gaps.
