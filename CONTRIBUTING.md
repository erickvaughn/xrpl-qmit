# Contributing to QMIT

QMIT is an independent research project, not an official XRPL Foundation or Ripple project. Its purpose is to make post-quantum migration safety requirements testable.

## Local checks

Use Python 3.10 or later (the current CI matrix covers 3.10–3.14). No external dependencies are required.

```sh
python -m unittest -v qsoc_state_model test_qmit shrincs_state_model test_shrincs_state algo_transition_model test_algo_transition
```

## Contributions

- Open an issue describing a specific migration invariant, evidence, and expected ledger behavior.
- Reference the upstream protocol documentation and a pinned rippled commit and amendment set for any native test.
- Keep model-only assertions separate from observations of real rippled execution.
- Include tests with changes, document preconditions and known limitations, and update the test matrix.
- Prefer existing protocol behavior and migration tooling over new consensus state where they solve the problem.
- Submit focused pull requests. All model CI jobs should pass.

## Responsible research

Use local isolated instances or authorized test environments. Never use real funds, production credentials, or unapproved production experiments. If research identifies a credible security vulnerability, report it privately through the affected project's security disclosure process before publishing exploit details. A hypothetical migration failure is not evidence of an exploitable current mainnet vulnerability.

Code contributions are made under the repository's ISC license. A separately submitted XLS may have its own licensing requirements.

See [ROADMAP.md](ROADMAP.md) for the proposed engineering sequence.
