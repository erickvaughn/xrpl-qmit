# QMIT post-quantum migration readiness framework

**Status: proposed research acceptance criteria, not an XRPL standard, security audit, or authorization to activate an amendment.** QMIT is an independent project. The criteria are intentionally broader than the implemented tests.

## Evidence baseline

The initial register credits only reproducible QMIT evidence from commit [401fbe77167c4af0e9b6e81792054971c05ed073](https://github.com/erickvaughn/xrpl-qmit/commit/401fbe77167c4af0e9b6e81792054971c05ed073). [Post-merge CI run 49007455588](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49007455588) passed on five Python versions (3.10 through 3.14); the Python 3.11 log reports 113 tests. These are executions of a common suite, not independent cryptographic validations.

| Domain | Criteria | Model evidence | Local adapter evidence | Unverified |
| --- | ---: | ---: | ---: | ---: |
| Account authorization | 4 | 3 | 0 | 1 |
| Algorithm migration | 4 | 3 | 0 | 1 |
| Financial obligations | 4 | 4 | 0 | 0 |
| Transaction and Batch security | 4 | 4 | 0 | 0 |
| Wallet recovery and signer safety | 4 | 1 | 3 | 0 |
| Validator and consensus authentication | 4 | 0 | 0 | 4 |
| Historical ledger integrity | 4 | 0 | 0 | 4 |
| Classical retirement | 4 | 1 | 0 | 3 |
| Total | 32 | 16 | 3 | 13 |

All 32 criteria remain open. Preliminary evidence on a row does not establish its acceptance condition. No native PQ result is credited in this snapshot.

## Evidence taxonomy

- **None:** no credited QMIT evidence for the criterion.
- **Model:** executable abstract state transitions, arithmetic or policy tests; not actual protocol processing.
- **Local:** actual local persistence/process behavior with synthetic callbacks; not production signing, rollback resistance or a deployed wallet.
- **Native:** execution against a pinned real implementation and feature set, with exact test names, commands, logs and observed outcomes.
- **Rehearsal:** isolated, representative integration or operational exercise with defined deployment conditions and acceptance thresholds.
- **Review:** independent review of relevant evidence and assumptions by qualified reviewers; record findings and disposition. Review is distinct from execution.

These categories are not interchangeable or a maturity score. Native results may demonstrate a specific invariant while leaving its deployment, governance or operational policy unresolved. Do not promote criteria solely on test count or source inspection.

## Acceptance and reporting

[criteria.json](criteria.json) records stable IDs, expected behavior, measurable acceptance conditions, required and credited evidence, exact preliminary test references and limitations. Required evidence identifies the primary additional evidence type, not the only approval necessary. Read the limitations with each row. Before claiming an acceptance condition is met:

1. Pin the exact target upstream revision, QMIT revision, enabled amendments, tools/dependencies and threat assumptions. Agree on the target deployment and responsible reviewers.
2. Record preconditions, expected/observed outputs, commands, logs or artifact hashes, failed and skipped cases, and reproducibility instructions. Use isolated environments and synthetic credentials.
3. Map each result to specific criterion IDs and scope. For operational gates, agree measurable thresholds with operators before testing; no universal timing or throughput threshold is assumed here.
4. Record unresolved failures and coverage gaps; do not promote partially covered criteria. Independent reviewers must distinguish policy decisions from implementation evidence.
5. Update the register schema and checker to include provenance and review metadata before crediting native/rehearsal/review evidence. Keep the historical snapshot and do not overwrite or reinterpret earlier results.
6. The relevant maintainers, operators and XRPL governance process decide any actual activation; QMIT provides research evidence only.

## Reproduce structural validation

From the repository root:

```sh
python readiness/check.py
python -m unittest -v readiness.test_check
```

The checker verifies initial schema, complete domain coverage, pinned reference format, test-name existence and conservative evidence classification. It does not authenticate historical CI logs, judge whether a cited test proves a criterion, or determine quantum security. The checker intentionally refuses evidence promotion under schema version 1.

## Relationship to existing research

The initial criteria build on [QSOC](../XLS-QSOC-Companion-Proposal.md), [the Batch model](../BATCH-ROTATION-MODEL.md), [durable signer-state management](../DURABLE-SIGNER-STATE.md), [the existing test matrix](../test-matrix.csv) and [native test documentation](../native/README.md). Only the existing Python CI workflow is extended to validate the new register. No native source, protocol model, or private disclosure materials are changed.

Public upstream reference points for future alignment: [XRPL Standards Discussion #295](https://github.com/XRPLF/XRPL-Standards/discussions/295), [XRPLF quantum migration experiments](https://pages.xrpl.foundation/quantum-migration/), [XRPLF/rippled](https://github.com/XRPLF/rippled) and [XRPL protocol documentation](https://xrpl.org/docs/references/protocol). This framework is a proposed QMIT research checklist, not a statement that upstream has omitted these requirements.
