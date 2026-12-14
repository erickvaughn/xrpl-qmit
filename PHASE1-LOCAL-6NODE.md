# Phase 1 local six-node rehearsal

On December 13, 2026 the operator reported agreement across six isolated local nodes running [XRPLF/rippled 5f17c29](https://github.com/XRPLF/rippled/tree/5f17c293ab9a84bf7057388e1e1af7321a7593e3). This is a single local rehearsal. The evidence archive is private and these results have not been independently reproduced.

## Setup and observations

Five validators and one observer shared an isolated loopback environment on private network 72401. The harness bound outgoing peer sockets to distinct source addresses because the default loopback source prevented recognition of fixed peers. The server code was unchanged. Validator identities remained classical throughout.

| Check | Operator observation |
| --- | --- |
| Connectivity | Each node had five peers, forming 15 undirected links. |
| Ledger agreement | All six nodes agreed on each of 109 validated ledger hashes, indices 4 through 112 inclusive. |
| Account payments | Ed25519, Falcon-512 and ML-DSA-65 transactions returned `tesSUCCESS` across the six nodes. |
| Rolling restart | Each node recovered in approximately six seconds. No fork was observed. |
| Older binary | A node running c9e7eee became amendment-blocked. Restoring the original binary recovered the node. |

## Interpretation and repeatability

An account signature exercises a different role from a validator signature. This run supplies no post-quantum validator result. OnChainManifests was absent from local genesis. The older binary lacked support for two enabled amendments, so that swap demonstrates incompatibility and recovery. A compatible rolling upgrade remains untested.

For replication, retain the exact binary and configuration digests, initial amendment set, timestamped peer identities and socket pairs, ledger hashes per node, validated transaction records, restart timing definition and all failures. Repeat from fresh state with separate network namespaces and compare the resulting connectivity and recovery measurements. No readiness criterion is promoted.
