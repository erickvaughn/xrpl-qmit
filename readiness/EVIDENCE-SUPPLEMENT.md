# Readiness evidence supplement (draft)

This records observed executions without modifying the historical schema-1 register. All 32 criteria remain open. Mapping indicates limited relevance, not satisfaction of acceptance criteria. Native cases include upstream cases; Beast counts are assertions, not independent security scenarios. Python counts are unittest cases. The native runs are separate pre-merge executions, not a combined or post-merge native run.

| PR | Type | Suite | Cases | Assertions | Failures | Candidate mapping |
| --- | --- | --- | ---: | ---: | ---: | --- |
| [#4](https://github.com/erickvaughn/xrpl-qmit/pull/4) | native | `xrpl.app.PayChan` | 55 | 3665 | 0 | AUTH-01, AUTH-03, AGIL-01, OBLG-02 (partial) |
| [#7](https://github.com/erickvaughn/xrpl-qmit/pull/7) | model | `test_storage_cost` | 10 | n/a | 0 | AGIL-04 (minimal) |
| [#8](https://github.com/erickvaughn/xrpl-qmit/pull/8) | tooling | `test_migration_evidence` | 20 | n/a | 0 | HIST-04 (minimal) |
| [#9](https://github.com/erickvaughn/xrpl-qmit/pull/9) | native | `xrpl.protocol.STValidation` | 8 | 235 | 0 | AGIL-01 (minimal) |
| [#10](https://github.com/erickvaughn/xrpl-qmit/pull/10) | native | `xrpl.app.Manifest` | 32 | 668 | 0 | CONS-01, CONS-03, AGIL-01 (partial) |
| [#11](https://github.com/erickvaughn/xrpl-qmit/pull/11) | native | `xrpl.app.ValidatorList` | 39 | 8761 | 0 | CONS-01, AGIL-02 (partial) |
| [#12](https://github.com/erickvaughn/xrpl-qmit/pull/12) | native | `xrpl.app.MultiSign` | 27 | 1152 | 0 | AUTH-01, AUTH-02, AUTH-04, AGIL-01, AGIL-02 (partial) |

## Evidence and limitations

### PR #4

The final head below changed documentation and the matrix only. Earlier [run 49011570540](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49011570540) recorded identical counts.

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/761788eb7dc34fa0876dc4cc63df610e6ebbaae2); [CI run 49020864372](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49020864372); [job 150781919110](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49020864372/job/150781919110). Upstream pin: `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. Regular-key and signer-list rotation with independent channel claims; inline key-form checks. Existing obligation continuity only; no complete obligation inventory, retirement policy, or cutoff.

### PR #7

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/91779b8c1b121f1b1afd06a19a1d1ee69f2a67ad); [CI run 49014852757](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49014852757); [job 150762436190](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49014852757/job/150762436190). Storage-cost sensitivity arithmetic. Illustrative rounded inputs; no measured deployment costs.

### PR #8

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/ee6c8bede36e708cebdb9f283464c63f49d3392c); [CI run 49021571549](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49021571549); [job 150784211624](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49021571549/job/150784211624). Structural validation of evidence records, including a two-row public sample. No ledger hash recomputation, consensus or independent archival provenance; HIST-01 remains uncredited.

### PR #9

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/fe4d0ed6b745e02494d5bed28ad3578b4635c5b2); [CI run 49021486659](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49021486659); [job 150783928410](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49021486659/job/150783928410). Upstream pin: `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. Positive SHRINCS validator-role signature round trip. Synthetic identity lookup, no rotation or trust continuity.

### PR #10

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/239c180ba949eb9243d7242e4573fd6dbf640232); [CI run 49022124602](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49022124602); [job 150786007131](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49022124602/job/150786007131). Upstream pin: `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. Mixed signing-key transitions, real ManifestCache resolution, stale replay and revocation. Classical master remains fixed; no network participation or master replacement.

### PR #11

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/480da49ba4dae30286e8d22b4753f10a00f7fbac), [run 49155553660](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49155553660), [job 151212129639](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49155553660/job/151212129639). Upstream pin `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. A synthetic publisher replaces a master under Falcon and SHRINCS gates. No identity equivalence, network quorum or liveness claim. Earlier run 49028873385 recorded 39 cases, 8754 assertions and three failures. Run 49040416243 stopped at formatting. Only the revised execution is counted.

### PR #12

[Tested commit](https://github.com/erickvaughn/xrpl-qmit/commit/b7ccfed7775b692712f57845740d41db3e87a667); [CI run 49041974174](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49041974174); [job 150850291562](https://github.com/erickvaughn/xrpl-qmit/actions/runs/49041974174/job/150850291562). Upstream pin: `c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438`. Mixed quorum, weighted rotation, master-disabled alternative authority, signature rejection and one feature gate. No complete indirect authorization inventory, recovery, tickets, UOV in this patch, or live network.

## Pending and excluded

CONS-02, CONS-04 and HIST-01 require isolated multi-node evidence; a structural checker is not evidence of chain preservation. Classical PayChan results at a separate develop pin are not counted in this PQ supplement. No confidential evidence is included.

## Validation

`python readiness/check_evidence.py` checks the supplement structure and criterion references, not the authenticity or completeness of remote logs. Preserve this register separately from the original readiness criteria. Independent review, operational thresholds and an agreed deployment baseline are still required.
