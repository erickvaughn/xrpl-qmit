# Account authority rotation at 5f17c29

Run `bash native/run-alpha-rotation.sh` in the image pinned in `.github/workflows/native-alpha-rotation.yml`. Use a clean checkout. The runner applies the MultiSign patch and a test-only forwarding method for ReadRecordingView::pred in UOVPeerGate_test.cpp. The runner preserves the diff, dependency and compiler details and the full suite log. It requires each of the seven named phases exactly once and a passing suite summary.

- QMIT-31 starts with a two-vote classical and Falcon list, then disables the master. The prior quorum replaces itself with Falcon, ML-DSA-65 and SLH-DSA at quorum three. A removed signer, insufficient votes and the disabled master must fail without consuming sequence or changing payment balances. The replacement quorum restores master access, demonstrated by a payment.
- QMIT-32 starts with a successful Falcon regular-key payment. The master replaces that key with ML-DSA-65. Check the persisted key, reject the former key and accept the new key and the unchanged master.

Each scenario uses a fresh jtx environment with synthetic identities and testable amendments. Run separately from other MultiSign patches. Phase labels share state within a scenario. They do not represent seven independent experiments. This tests authorized restoration with an intact quorum. Loss of all authority, live activation, wallet recovery and global readiness remain outside scope.
