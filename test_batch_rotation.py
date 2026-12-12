"""Defensive model tests. No real keys, signatures, or network traffic."""
import unittest
from batch_rotation_model import Batch, Device, Ledger, Mode, Reject, Result, validate


class BatchRotationTests(unittest.TestCase):
    def setUp(self):
        self.ledger = Ledger('k1', master_disabled=True)
        self.batch = Batch('k1', 'k2', 1)
        self.device = Device(frozenset({'k1'}), 'k1')

    def test_master_disable_requires_master(self):
        with self.assertRaises(Reject):
            Ledger('k1').disable_master('k1')

    def test_inner_master_disable_is_rejected(self):
        with self.assertRaises(Reject):
            Ledger('k1').disable_master('master', inner=True)

    def test_master_disable_requires_alternative(self):
        with self.assertRaises(Reject):
            Ledger('').disable_master('master')

    def test_standalone_master_disable(self):
        l = Ledger('k1').disable_master('master')
        self.assertFalse(l.authorize('master'))
        self.assertTrue(l.authorize('k1'))

    def test_exposure_before_validation(self):
        l = self.ledger.publish('k1')
        self.assertEqual(l.exposed_live_authority(), frozenset({'k1'}))

    def test_success_retires_old_key(self):
        out = validate(self.ledger, self.batch)
        self.assertTrue(out.rotation_applied and out.work_applied)
        self.assertEqual((out.ledger.regular, out.ledger.sequence, out.ledger.fees), ('k2', 4, 40))
        self.assertFalse(out.ledger.authorize('k1'))
        self.assertFalse(out.ledger.exposed_live_authority())

    def test_independent_work_failure_keeps_rotation(self):
        for result in (Result.TEC, Result.NON_INCLUDED):
            with self.subTest(result=result):
                out = validate(self.ledger, self.batch, work=result)
                self.assertTrue(out.rotation_applied)
                self.assertFalse(out.work_applied)
                self.assertEqual(out.ledger.regular, 'k2')

    def test_all_or_nothing_work_failure_rolls_back_rotation(self):
        b = Batch('k1', 'k2', 1, Mode.ALL_OR_NOTHING)
        out = validate(self.ledger, b, work=Result.TEC)
        self.assertFalse(out.rotation_applied or out.work_applied)
        self.assertEqual((out.ledger.regular, out.ledger.fees, out.ledger.sequence), ('k1', 40, 2))
        self.assertIn('k1', out.ledger.exposed_live_authority())

    def test_work_first_nonincluded_causes_sequence_gap(self):
        b = Batch('k1', 'k2', 1, rotation_first=False)
        out = validate(self.ledger, b, work=Result.NON_INCLUDED)
        self.assertFalse(out.rotation_applied)
        self.assertEqual(out.rotation, Result.NON_INCLUDED)

    def test_outer_tec_does_not_rotate(self):
        out = validate(self.ledger, self.batch, outer=Result.TEC)
        self.assertEqual((out.ledger.regular, out.ledger.fees, out.ledger.sequence), ('k1', 40, 2))
        self.assertIn('k1', out.ledger.exposed_live_authority())

    def test_nonincluded_does_not_erase_exposure(self):
        out = validate(self.ledger, self.batch, outer=Result.NON_INCLUDED)
        self.assertEqual(out.ledger.sequence, 1)
        self.assertEqual(out.ledger.fees, 0)
        self.assertIn('k1', out.ledger.exposed_live_authority())

    def test_outer_success_not_proof_of_rotation(self):
        out = validate(self.ledger, self.batch, rotation=Result.TEC)
        self.assertEqual(out.outer, Result.TES)
        self.assertFalse(out.rotation_applied)
        self.assertTrue(out.work_applied)
        self.assertIn('k1', out.ledger.exposed_live_authority())

    def test_rotation_failure_without_sequence_blocks_work(self):
        out = validate(self.ledger, self.batch, rotation=Result.NON_INCLUDED)
        self.assertFalse(out.rotation_applied or out.work_applied)
        self.assertEqual(out.work, Result.NON_INCLUDED)

    def test_channel_scope_survives_regular_key_rotation(self):
        out = validate(self.ledger, self.batch)
        self.assertEqual(out.ledger.channel_key, self.ledger.channel_key)
        self.assertTrue(out.ledger.channel_authorize('channel-key'))
        self.assertFalse(out.ledger.channel_authorize('k2'))

    def test_shared_channel_key_is_public_before_batch(self):
        l = Ledger('k1', master_disabled=True, channel_key='k1')
        self.assertIn('k1', l.exposed_live_authority())
        out = validate(l, self.batch)
        self.assertFalse(out.ledger.authorize('k1'))
        self.assertTrue(out.ledger.channel_authorize('k1'))

    def test_reject_fresh_candidate_that_is_already_public(self):
        b = Batch('k1', 'channel-key', 1)
        out = validate(self.ledger, b)
        self.assertFalse(out.rotation_applied)

    def test_replay_old_batch_does_not_rotate_again(self):
        out = validate(self.ledger, self.batch)
        replay = validate(out.ledger, self.batch)
        self.assertEqual(replay.outer, Result.NON_INCLUDED)
        self.assertEqual(replay.ledger, out.ledger)

    def test_persist_next_key_before_preparing(self):
        for durable, coordinated in ((False, True), (True, False)):
            with self.assertRaises(Reject):
                self.device.prepare(self.ledger, 'k2', durable=durable, coordinated=coordinated)

    def test_device_commits_only_after_validated_terminal_state(self):
        d = self.device.prepare(self.ledger, 'k2', durable=True, coordinated=True)
        self.assertEqual(d.live, 'k1')
        self.assertIn('k2', d.known)
        with self.assertRaises(Reject):
            d.reconcile(self.ledger, validated=False, terminal=False)
        with self.assertRaises(Reject):
            d.reconcile(self.ledger, validated=True, terminal=False)
        out = validate(self.ledger, d.pending)
        self.assertEqual(d.reconcile(out.ledger, validated=True, terminal=True).live, 'k2')

    def test_duplicate_prepare_while_pending_is_blocked(self):
        d = self.device.prepare(self.ledger, 'k2', durable=True, coordinated=True)
        with self.assertRaises(Reject):
            d.prepare(self.ledger, 'k3', durable=True, coordinated=True)

    def test_backup_missing_next_key_cannot_claim_recovery(self):
        out = validate(self.ledger, self.batch)
        with self.assertRaises(Reject):
            self.device.reconcile(out.ledger, validated=True, terminal=True)

    def test_stale_device_rejects_signing_with_previous_key(self):
        out = validate(self.ledger, self.batch)
        with self.assertRaises(Reject):
            self.device.prepare(out.ledger, 'k3', durable=True, coordinated=True)

    def test_failed_batch_preserves_old_live_key_but_blocks_normal_retry(self):
        d = self.device.prepare(self.ledger, 'k2', durable=True, coordinated=True)
        out = validate(self.ledger, d.pending, outer=Result.TEC)
        reconciled = d.reconcile(out.ledger, validated=True, terminal=True)
        self.assertEqual(reconciled.live, 'k1')
        with self.assertRaises(Reject):
            reconciled.prepare(out.ledger, 'k3', durable=True, coordinated=True)

    def test_pending_seed_recovery_after_restart(self):
        d = self.device.prepare(self.ledger, 'k2', durable=True, coordinated=True)
        out = validate(self.ledger, d.pending)
        restored = Device(d.known, d.live, d.pending)
        self.assertEqual(restored.reconcile(out.ledger, validated=True, terminal=True).live, 'k2')


if __name__ == '__main__':
    unittest.main()
