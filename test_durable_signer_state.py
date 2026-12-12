"""Exercise real local persistence and process locks with synthetic keys."""
import multiprocessing as mp
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from durable_signer_state import CounterAuthority, Health, Refused, stateless_only

KEY = b'K' * 48
OTHER = b'X' * 48
OPTS = dict(health=Health.HEALTHY, allow_stateful=True, continuity_attested=True)


def _crash_after_commit(path):
    a = CounterAuthority(path)
    a.sign(KEY, 32, lambda slot: os._exit(17 if slot == 0 else 18), **OPTS)


def _hold_lock(path, ready, release, results):
    def callback(slot):
        ready.set()
        if not release.wait(15):
            raise RuntimeError('release timeout')
        return slot
    results.put(CounterAuthority(path).sign(KEY, 32, callback, **OPTS))


class DurableSignerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'authority'
        self.a = CounterAuthority.provision_fresh(
            self.path, KEY, 32, fresh_key_attested=True)

    def sign(self, authority=None, **overrides):
        return (authority or self.a).sign(KEY, 32, lambda slot: slot,
                                         **(OPTS | overrides))

    def next_counter(self):
        with sqlite3.connect(self.a.db) as c:
            return c.execute('SELECT next FROM counter').fetchone()[0]

    def test_stateless_is_default(self):
        self.assertIsNone(self.a.sign(KEY, 32, lambda slot: slot, health=Health.HEALTHY))
        self.assertEqual(self.next_counter(), 0)

    def test_unknown_compromised_retired_health_blocks_both_paths(self):
        for health in (Health.UNKNOWN, Health.COMPROMISED, Health.RETIRED):
            with self.subTest(health=health):
                with self.assertRaises(Refused):
                    self.a.sign(KEY, 32, lambda _: self.fail('callback invoked'),
                                health=health)
                with self.assertRaises(Refused):
                    self.sign(health=health)

    def test_explicit_stateless_only_after_seed_restore(self):
        self.assertIsNone(stateless_only(lambda slot: slot, health=Health.HEALTHY,
                                         exclusive_policy=True))
        with self.assertRaises(Refused):
            stateless_only(lambda slot: slot, health=Health.HEALTHY)

    def test_continuity_uncertain_uses_stateless(self):
        self.assertIsNone(self.sign(continuity_attested=False))
        self.assertEqual(self.next_counter(), 0)

    def test_commit_visible_before_callback(self):
        def callback(slot):
            self.assertEqual((slot, self.next_counter()), (0, 1))
            return slot
        self.assertEqual(self.a.sign(KEY, 32, callback, **OPTS), 0)

    def test_restart_uses_authoritative_state(self):
        self.assertEqual(self.sign(), 0)
        self.assertEqual(self.sign(CounterAuthority(self.path)), 1)
        self.assertEqual(self.next_counter(), 2)

    def test_stale_wallet_copy_does_not_reset_authority(self):
        old_wallet = CounterAuthority(self.path)
        self.assertEqual(self.sign(), 0)
        self.assertEqual(self.sign(old_wallet), 1)
        self.assertEqual(self.sign(), 2)

    def test_provision_requires_fresh_key_attestation_and_new_directory(self):
        with self.assertRaises(Refused):
            CounterAuthority.provision_fresh(Path(self.temp.name) / 'other', KEY, 32)
        with self.assertRaises(FileExistsError):
            CounterAuthority.provision_fresh(self.path, KEY, 32, fresh_key_attested=True)
        self.assertEqual(self.next_counter(), 0)

    def test_missing_database_not_recreated(self):
        self.a.db.unlink()
        self.assertIsNone(self.sign())
        self.assertFalse(self.a.db.exists())

    def test_corrupt_database_falls_back(self):
        self.a.db.write_bytes(b'not a database')
        self.assertIsNone(self.sign())

    def test_missing_lock_refuses_instead_of_creating_new_lock(self):
        self.a.lock.unlink()
        with self.assertRaises(Refused):
            self.sign()
        self.assertFalse(self.a.lock.exists())

    def test_key_or_budget_mismatch_does_not_consume_slot(self):
        self.assertIsNone(self.a.sign(OTHER, 32, lambda slot: slot, **OPTS))
        self.assertIsNone(self.a.sign(KEY, 256, lambda slot: slot, **OPTS))
        self.assertEqual(self.next_counter(), 0)

    def test_exhaustion_committed_before_final_slot(self):
        for expected in range(31):
            self.assertEqual(self.sign(), expected)
        def last(slot):
            self.assertEqual((slot, self.next_counter()), (31, 32))
            return slot
        self.assertEqual(self.a.sign(KEY, 32, last, **OPTS), 31)
        self.assertIsNone(self.sign())
        self.assertEqual(self.next_counter(), 32)

    def test_callback_failure_burns_slot_and_never_retries(self):
        seen = []
        def fail(slot):
            seen.append(slot)
            raise RuntimeError('signer error')
        with self.assertRaisesRegex(RuntimeError, 'signer error'):
            self.a.sign(KEY, 32, fail, **OPTS)
        self.assertEqual(seen, [0])
        self.assertEqual(self.sign(), 1)

    def test_process_death_after_commit_burns_slot(self):
        ctx = mp.get_context('spawn')
        p = ctx.Process(target=_crash_after_commit, args=(str(self.path),))
        p.start()
        try:
            p.join(15)
            self.assertEqual(p.exitcode, 17)
        finally:
            if p.is_alive():
                p.terminate()
                p.join(5)
        self.assertEqual(self.sign(), 1)

    def test_cross_process_lock_held_through_callback(self):
        ctx = mp.get_context('spawn')
        ready, release = ctx.Event(), ctx.Event()
        results = ctx.Queue()
        p = ctx.Process(target=_hold_lock, args=(str(self.path), ready, release, results))
        p.start()
        try:
            self.assertTrue(ready.wait(10))
            with self.assertRaises(Refused):
                self.sign(CounterAuthority(self.path))
            with self.assertRaises(Refused):
                self.sign(allow_stateful=False)
            release.set()
            self.assertEqual(results.get(timeout=10), 0)
            p.join(10)
            self.assertEqual(p.exitcode, 0)
        finally:
            release.set()
            if p.is_alive():
                p.terminate()
                p.join(5)
            results.close()
            results.join_thread()
        self.assertEqual(self.sign(), 1)

    def test_known_restore_requires_stateless_even_with_valid_database(self):
        self.assertEqual(self.sign(), 0)
        self.assertIsNone(self.sign(continuity_attested=False))
        self.assertEqual(self.next_counter(), 1)

    def test_zero_budget_stateless(self):
        a = CounterAuthority.provision_fresh(Path(self.temp.name) / 'validator',
                                             OTHER, 0, fresh_key_attested=True)
        self.assertIsNone(a.sign(OTHER, 0, lambda slot: slot, **OPTS))

    def test_malformed_counter_never_reserves(self):
        with sqlite3.connect(self.a.db) as c:
            c.execute("UPDATE counter SET next=-1")
        self.assertIsNone(self.sign())

    def test_connection_failure_never_issues_stateful_slot(self):
        from unittest.mock import patch
        with patch('durable_signer_state._connect', side_effect=sqlite3.OperationalError):
            self.assertIsNone(self.sign())
        self.assertEqual(self.next_counter(), 0)

    def test_commit_failure_before_commit_does_not_issue_slot(self):
        from unittest.mock import patch
        from durable_signer_state import _connect
        conn = _connect(self.a.db)

        class FaultBeforeCommit:
            def __getattr__(self, name):
                return getattr(conn, name)

            def commit(self):
                raise sqlite3.OperationalError('injected pre-commit error')

        seen = []
        with patch('durable_signer_state._connect', return_value=FaultBeforeCommit()):
            self.a.sign(KEY, 32, seen.append, **OPTS)
        self.assertEqual(seen, [None])
        self.assertEqual(self.next_counter(), 0)
        self.assertEqual(self.sign(), 0)

    def test_commit_succeeds_but_acknowledgement_fails_burns_slot(self):
        from unittest.mock import patch
        from durable_signer_state import _connect
        conn = _connect(self.a.db)

        class FaultAfterCommit:
            def __getattr__(self, name):
                return getattr(conn, name)

            def commit(self):
                conn.commit()
                raise sqlite3.OperationalError('injected post-commit error')

        seen = []
        with patch('durable_signer_state._connect', return_value=FaultAfterCommit()):
            self.a.sign(KEY, 32, seen.append, **OPTS)
        self.assertEqual(seen, [None])
        self.assertEqual(self.next_counter(), 1)
        self.assertEqual(self.sign(), 1)

    def test_external_sqlite_writer_busy_does_not_issue_slot(self):
        # An unexpected database writer is outside the cooperative lock
        # protocol. It is not permission to sign statefully.
        conn = sqlite3.connect(self.a.db, isolation_level=None)
        try:
            conn.execute('BEGIN IMMEDIATE')
            self.assertIsNone(self.sign())
        finally:
            conn.close()
        self.assertEqual(self.next_counter(), 0)
        self.assertEqual(self.sign(), 0)

    def test_last_slot_callback_failure_persists_exhaustion(self):
        for expected in range(31):
            self.assertEqual(self.sign(), expected)

        def fail(slot):
            self.assertEqual((slot, self.next_counter()), (31, 32))
            raise RuntimeError('last slot failed')

        with self.assertRaisesRegex(RuntimeError, 'last slot failed'):
            self.a.sign(KEY, 32, fail, **OPTS)
        self.assertIsNone(self.sign(CounterAuthority(self.path)))
        self.assertEqual(self.next_counter(), 32)

    def test_reentrant_signing_refused_while_callback_holds_lock(self):
        def callback(slot):
            with self.assertRaises(Refused):
                self.sign()
            with self.assertRaises(Refused):
                self.sign(allow_stateful=False)
            return slot

        self.assertEqual(self.a.sign(KEY, 32, callback, **OPTS), 0)
        self.assertEqual(self.sign(), 1)

    def test_stateless_callback_failure_is_not_retried(self):
        seen = []

        def fail(slot):
            seen.append(slot)
            raise RuntimeError('stateless error')

        with self.assertRaisesRegex(RuntimeError, 'stateless error'):
            self.a.sign(KEY, 32, fail, health=Health.HEALTHY)
        self.assertEqual(seen, [None])
        self.assertEqual(self.next_counter(), 0)


if __name__ == '__main__':
    unittest.main()
