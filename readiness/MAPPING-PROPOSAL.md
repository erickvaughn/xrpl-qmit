# Proposed evidence mapping for the schema-1 register

Review baseline [179ca03](https://github.com/erickvaughn/xrpl-qmit/tree/179ca039649299e2bae5b220dfe7859906c1f916). Keep [all 32 criteria](criteria.json) open. This proposal adds no acceptance decisions. Partial means a direct exercise of part of a requirement. Minimal means a single positive vector, model dimension or tooling check. Neither level transfers to a different build or a live network.

| PR | Criterion | Level | Evidence and remaining gap |
| --- | --- | --- | --- |
| [#4](https://github.com/erickvaughn/xrpl-qmit/pull/4) | AUTH-01 | partial | Channel claims survive account key changes. Other authorization paths need their own controls. |
| [#4](https://github.com/erickvaughn/xrpl-qmit/pull/4) | AUTH-03 | partial | Channel key independence across rotation. No retirement transition. |
| [#4](https://github.com/erickvaughn/xrpl-qmit/pull/4) | AGIL-01 | partial | Several key families in account roles. No complete role by algorithm matrix. |
| [#4](https://github.com/erickvaughn/xrpl-qmit/pull/4) | OBLG-02 | partial | Outstanding claims under existing rules. No cutoff or settlement comparison. |
| [#7](https://github.com/erickvaughn/xrpl-qmit/pull/7) | AGIL-04 | minimal | Illustrative storage inputs only. Measure real deployment resource costs. |
| [#8](https://github.com/erickvaughn/xrpl-qmit/pull/8) | HIST-04 | minimal | Checks record structure. Independently recompute and compare ledger history before crediting preservation. |
| [#9](https://github.com/erickvaughn/xrpl-qmit/pull/9) | AGIL-01 | minimal | One positive validator signature round trip with synthetic lookup. No identity transition. |
| [#10](https://github.com/erickvaughn/xrpl-qmit/pull/10) | CONS-01 | partial | Signing key rotation with a fixed master. No network trust measurement. |
| [#10](https://github.com/erickvaughn/xrpl-qmit/pull/10) | CONS-03 | partial | Cache handles stale sequence and revocation. No end-to-end consensus exercise. |
| [#10](https://github.com/erickvaughn/xrpl-qmit/pull/10) | AGIL-01 | partial | Mixed signing keys in manifests. No complete role matrix. |
| [#11](https://github.com/erickvaughn/xrpl-qmit/pull/11) | CONS-01 | partial | Publisher changes the trusted master. Identity continuity and network trust remain unproven. |
| [#11](https://github.com/erickvaughn/xrpl-qmit/pull/11) | AGIL-02 | partial | Falcon and SHRINCS enablement paths. No network rollout or rollback rehearsal. |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | AUTH-01 | partial | Direct mixed quorum exercised. Other paths remain open. |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | AUTH-02 | partial | Master disabled with an alternate quorum. Inner master-disable paths remain open. |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | AUTH-04 | partial | Weighted list replacement and insufficient quorum. Recovery and indirect inventory remain open. |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | AGIL-01 | partial | Selected mixed key families only. No exhaustive combinations. |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | AGIL-02 | partial | One amendment gate. No complete activation or rollback sequence. |

## Exclusions

Leave HIST-01 uncredited by #8 and CONS-01 uncredited by #9. CONS-02 and CONS-04 still require isolated network evidence. Keep the classical baseline separate. Revisit each row after independent review of its pinned run and repeat it before transferring any claim to a newer revision.
