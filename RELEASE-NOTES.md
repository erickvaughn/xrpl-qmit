# Release notes: QMIT v0.1

## Initial public research preview

QMIT provides a small, executable model of candidate payment-channel migration rules for review by XRPL maintainers. It complements the post-quantum signature work discussed in XRPL Standards Discussion #295.

### Included

- QSOC candidate specification with a settlement/reopening alternative.
- Dependency-free Python state model.
- 20 model tests (including 2,145 bounded claim/amount cases within one test).
- 16-row native regression backlog and engineering roadmap.
- ISC license, contributor instructions and CI across Python 3.10–3.14.

### Reproduction

```sh
python -m unittest -v qsoc_state_model test_qmit
```

[Initial verified CI run](https://github.com/erickvaughn/xrpl-qmit/actions/runs/48947483023).

### Known limitations

No actual cryptographic verification, native rippled execution, test-network testing, production vulnerability demonstration, performance benchmark, or independent security audit. The model abstracts authorization and expiration. The need for claim anchoring, versus settlement and reopening, remains an open research question. No official XLS number or maintainer endorsement has been obtained.

This file documents the research preview. It does not itself create a GitHub release or Git tag.

## Unreleased: signer state and algorithm transitions

Not a release and not a tag. Model-only additions on top of the v0.1 notes and the native PayChan regression.

- SHRINCS stateful-counter model: persist-before-sign, reuse detection, and the XRPL cases where account `Sequence` is not that counter.
- Algorithm-transition model: five AlphaNet-labelled key moves without a chain reset, channel public keys across later account rotations, and the 33-byte versus 49-byte key-field boundary at rippled `53ec2bd9`.
- 63 Python unit tests. The native PayChan patch is unchanged, so the native workflow is not part of this change.
- Follow-up against the PQ branches: inline Falcon and SHRINCS keys, published-once Dilithium and UOV keys, memory-only and file-backed counter state, and the amendment and unpublished-key retries. Transaction type codes are not recorded.
- Requirements write-up: [SHRINCS-XRPL-Signer-Requirements.md](SHRINCS-XRPL-Signer-Requirements.md).
