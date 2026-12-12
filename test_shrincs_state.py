"""XRPL cases where an account nonce is not a SHRINCS counter.

The ledger model applies one named result at a time. It does not sign and it
does not store a counter. The signer model is the only place a counter moves.
"""

from dataclasses import replace
import unittest

from shrincs_state_model import (
    Acct,
    Component,
    Ledger,
    Reject,
    ResultClass,
    Signer,
    ValidatorState,
    XRPL_ACCOUNT_STRUCTURE,
    XRPL_VALIDATOR_STRUCTURE,
    audit,
    sequence_as_counter,
    tx_message,
    verifier_sees_reuse,
)

KEY = bytes([11]) * 48


def ledger(*rows, index=1):
    return Ledger(index, rows)


def naive(key_id, sequence, message):
    return (key_id, sequence_as_counter(sequence), message)


class XrplCounterFailures(unittest.TestCase):
    def test_narrow_success_path_does_not_make_sequence_a_counter(self):
        # Two included transactions on one account use two sequences. A naive
        # binding happens to avoid reuse here. The tests below remove that
        # narrow condition. Sequence is still not a key counter.
        led = ledger(('a', Acct(sequence=5)))
        first = tx_message('a', 5, 10, b'one')
        led = led.submit('a', ResultClass.TES, sequence=5, fee=10, body=b'one')
        second = tx_message('a', 6, 10, b'two')
        led.submit('a', ResultClass.TES, sequence=6, fee=10, body=b'two')
        audit([naive('k', 5, first), naive('k', 6, second)])
        signer = Signer('k', KEY, 32)
        signer, sig0 = signer.sign(first)
        _, sig1 = signer.sign(second)
        self.assertEqual((sig0.counter, sig1.counter), (0, 1))
        self.assertNotEqual(sig1.counter, 6)

    def test_unincluded_results_reuse_sequence_on_a_new_message(self):
        start = ledger(('a', Acct(sequence=5)))
        for result in (ResultClass.TEM, ResultClass.TEF, ResultClass.TER):
            with self.subTest(result=result):
                led = start.submit('a', result, sequence=5, fee=10, body=b'bad')
                self.assertEqual(led.account('a').sequence, 5)
                led = led.submit('a', ResultClass.TES, sequence=5, fee=12, body=b'retry')
                self.assertEqual(led.account('a').sequence, 6)
                bad = tx_message('a', 5, 10, b'bad')
                retry = tx_message('a', 5, 12, b'retry')
                with self.assertRaisesRegex(Reject, 'counter reuse'):
                    audit([naive('k', 5, bad), naive('k', 5, retry)])
                signer = Signer('k', KEY, 32)
                signer, first = signer.sign(bad)
                _, second = signer.sign(retry)
                self.assertEqual((first.counter, second.counter), (0, 1))
                self.assertEqual(led.account('a').sequence, 6)
                self.assertNotEqual(second.counter, led.account('a').sequence)

    def test_expired_last_ledger_keeps_sequence(self):
        led = ledger(('a', Acct(sequence=5)), index=10).close()
        self.assertEqual(led.index, 11)
        led = led.submit(
            'a', ResultClass.EXPIRED, sequence=5, fee=10, body=b'late', last_ledger=10,
        )
        self.assertEqual(led.account('a').sequence, 5)
        led = led.submit('a', ResultClass.TES, sequence=5, fee=10, body=b'again')
        late = tx_message('a', 5, 10, b'late')
        again = tx_message('a', 5, 10, b'again')
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('k', 5, late), naive('k', 5, again)])
        signer, first = Signer('k', KEY, 32).sign(late)
        _, second = signer.sign(again)
        self.assertEqual((first.counter, second.counter), (0, 1))

    def test_fee_bump_is_one_sequence_and_two_messages(self):
        led = ledger(('a', Acct(sequence=5)))
        led = led.submit('a', ResultClass.REPLACED, sequence=5, fee=10, body=b'low')
        self.assertEqual(led.account('a').sequence, 5)
        with self.assertRaisesRegex(Reject, 'fee bump'):
            led.submit('a', ResultClass.TES, sequence=5, fee=10, body=b'other')
        with self.assertRaisesRegex(Reject, 'replacement must differ'):
            led.submit('a', ResultClass.TES, sequence=5, fee=20, body=b'low')
        led = led.submit('a', ResultClass.TES, sequence=5, fee=20, body=b'high')
        self.assertEqual(led.account('a').sequence, 6)
        low = tx_message('a', 5, 10, b'low')
        high = tx_message('a', 5, 20, b'high')
        self.assertNotEqual(low, high)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('k', 5, low), naive('k', 5, high)])
        signer, first = Signer('k', KEY, 32).sign(low)
        _, second = signer.sign(high)
        self.assertEqual((first.counter, second.counter), (0, 1))

    def test_shared_regular_key_collides_when_sequences_match(self):
        led = ledger(
            ('alice', Acct(sequence=4, regular_key='shared')),
            ('bob', Acct(sequence=4, regular_key='shared')),
        )
        self.assertEqual(led.account('alice').regular_key, led.account('bob').regular_key)
        left = tx_message('alice', 4, 10, b'pay-carol')
        right = tx_message('bob', 4, 10, b'pay-dave')
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('shared', 4, left), naive('shared', 4, right)])
        signer, a = Signer('shared', KEY, 32).sign(left)
        signer, b = signer.sign(right)
        self.assertEqual((a.counter, b.counter), (0, 1))
        led = led.submit('alice', ResultClass.TES, sequence=4, fee=10, body=b'pay-carol')
        led = led.submit('bob', ResultClass.TES, sequence=4, fee=10, body=b'pay-dave')
        self.assertEqual(led.account('alice').sequence, 5)
        self.assertEqual(led.account('bob').sequence, 5)
        self.assertEqual(signer.counter, 2)
        self.assertNotIn('counter', Ledger.__dataclass_fields__)

    def test_shared_signer_list_entry_is_one_counter(self):
        led = ledger(
            ('alice', Acct(sequence=7, signers=('shared',))),
            ('bob', Acct(sequence=7, signers=('shared',))),
        )
        self.assertIn('shared', led.account('alice').signers)
        self.assertIn('shared', led.account('bob').signers)
        messages = (
            tx_message('alice', 7, 10, b'alice-tx'),
            tx_message('bob', 7, 10, b'bob-tx'),
        )
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('shared', 7, msg) for msg in messages])
        signer = Signer('shared', KEY, 32)
        for index, message in enumerate(messages):
            signer, sig = signer.sign(message)
            self.assertEqual(sig.counter, index)
        self.assertEqual(led.account('alice').sequence, 7)
        self.assertEqual(signer.counter, 2)

    def test_off_ledger_claims_do_not_advance_sequence(self):
        led = ledger(('src', Acct(sequence=9, regular_key='account-key')))
        # The channel key is not the account regular key. A claim is not a
        # transaction, so submit() is not called and Sequence stays put.
        claims = (
            tx_message('chan', 0, 0, b'channel-id:100'),
            tx_message('chan', 0, 0, b'channel-id:250'),
        )
        self.assertNotEqual(claims[0], claims[1])
        before = led.account('src').sequence
        self.assertEqual(before, 9)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('claim-key', before, msg) for msg in claims])
        signer = Signer('claim-key', bytes([21]) * 48, 32)
        for index, message in enumerate(claims):
            signer, sig = signer.sign(message)
            self.assertEqual(sig.counter, index)
        self.assertEqual(led.account('src').sequence, before)
        self.assertNotEqual(signer.key_id, led.account('src').regular_key)

    def test_ticket_sequence_zero_is_not_a_counter(self):
        led = ledger(('a', Acct(sequence=10)))
        led = led.create_tickets('a', 2, sequence=10, fee=10)
        acct = led.account('a')
        self.assertEqual((acct.sequence, acct.tickets), (13, frozenset((11, 12))))
        led = led.submit('a', ResultClass.TEM, sequence=0, ticket=11, fee=10, body=b'first')
        self.assertIn(11, led.account('a').tickets)
        led = led.submit('a', ResultClass.TES, sequence=0, ticket=11, fee=10, body=b'second')
        self.assertNotIn(11, led.account('a').tickets)
        self.assertIn(12, led.account('a').tickets)
        self.assertEqual(led.account('a').sequence, 13)
        first = tx_message('a', 0, 10, b'first', ticket=11)
        second = tx_message('a', 0, 10, b'second', ticket=11)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('k', 0, first), naive('k', 0, second)])
        # Distinct tickets still both carry Sequence 0.
        other = tx_message('a', 0, 10, b'ticket-12', ticket=12)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([naive('k', 0, second), naive('k', 0, other)])
        signer = Signer('k', KEY, 32)
        signer, a = signer.sign(first)
        signer, b = signer.sign(second)
        _, c = signer.sign(other)
        self.assertEqual((a.counter, b.counter, c.counter), (0, 1, 2))

    def test_two_accounts_can_share_a_ticket_number(self):
        led = ledger(
            ('alice', Acct(sequence=3, regular_key='shared', tickets=frozenset((11,)))),
            ('bob', Acct(sequence=8, regular_key='shared', tickets=frozenset((11,)))),
        )
        left = tx_message('alice', 0, 10, b'alice', ticket=11)
        right = tx_message('bob', 0, 10, b'bob', ticket=11)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([
                naive('shared', 11, left),
                naive('shared', 11, right),
            ])
        signer, a = Signer('shared', KEY, 32).sign(left)
        _, b = signer.sign(right)
        self.assertEqual((a.counter, b.counter), (0, 1))
        led = led.submit('alice', ResultClass.TES, sequence=0, ticket=11, fee=10, body=b'alice')
        led = led.submit('bob', ResultClass.TES, sequence=0, ticket=11, fee=10, body=b'bob')
        self.assertNotIn(11, led.account('alice').tickets)
        self.assertNotIn(11, led.account('bob').tickets)
        self.assertEqual(led.account('alice').sequence, 3)

    def test_stateless_fallback_does_not_move_the_stateful_counter(self):
        signer = Signer('k', KEY, 32)
        signer, sig = signer.sign(b'early', Component.STATELESS)
        self.assertEqual(sig.component, Component.STATELESS)
        self.assertEqual(signer.counter, 0)
        signer, sig = signer.sign(b'later')
        self.assertEqual((sig.component, sig.counter), (Component.STATEFUL, 0))

    def test_seed_restore_and_device_split_are_outside_the_ledger(self):
        signer = Signer('k', KEY, 32)
        for i in range(3):
            signer, _ = signer.sign(b'm%d' % i)
        restored = signer.mark_uncertain()
        with self.assertRaisesRegex(Reject, 'stateful'):
            restored.sign(b'more', Component.STATEFUL)
        restored, sig = restored.sign(b'recovery')
        self.assertIsNone(sig.counter)
        self.assertEqual(sig.public_key, signer.public_key)
        rolled = signer.naive_rollback()
        _, reused = rolled.sign(b'after-restore')
        self.assertEqual(reused.counter, 0)
        phone, a = signer.sign(b'phone')
        laptop, b = signer.sign(b'laptop')
        self.assertEqual(a.counter, b.counter)
        self.assertEqual(phone.counter, laptop.counter)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([
                (a.key_id, a.counter, a.message),
                (b.key_id, b.counter, b.message),
            ])


class CounterFileState(unittest.TestCase):
    def test_counter_file_never_hands_out_a_slot_twice(self):
        # ShrincsState.h on xrplf/alphanet-shrincs-validator-keys.
        key = bytes([4]) * 48
        other = bytes([5]) * 48
        empty = ValidatorState()
        state, missing = empty.take(key, XRPL_ACCOUNT_STRUCTURE)
        self.assertIsNone(missing)
        self.assertEqual(state.records, ())
        state = empty.create(key, XRPL_ACCOUNT_STRUCTURE)
        with self.assertRaisesRegex(Reject, 'already exists'):
            state.create(key, XRPL_ACCOUNT_STRUCTURE)
        held, locked = state.take(key, XRPL_ACCOUNT_STRUCTURE, locked_by_other=True)
        self.assertIsNone(locked)
        self.assertEqual(held.records[0].next_counter, 0)
        failed, unwritten = state.take(key, XRPL_ACCOUNT_STRUCTURE, write_ok=False)
        self.assertIsNone(unwritten)
        self.assertEqual(failed.records[0].next_counter, 0)
        mismatched, wrong_shape = state.take(key, XRPL_VALIDATOR_STRUCTURE)
        self.assertIsNone(wrong_shape)
        planted = ValidatorState((
            replace(state.records[0], public_key=other),
        ))
        planted, foreign = planted.take(key, XRPL_ACCOUNT_STRUCTURE)
        self.assertIsNone(foreign)
        state, first = state.take(key, XRPL_ACCOUNT_STRUCTURE)
        state, second = state.take(key, XRPL_ACCOUNT_STRUCTURE)
        self.assertEqual((first, second), (0, 1))
        self.assertEqual(state.records[0].next_counter, 2)
        # A validator signing key allows no stateful signature.
        validators = empty.create(other, XRPL_VALIDATOR_STRUCTURE)
        validators, counter = validators.take(other, XRPL_VALIDATOR_STRUCTURE)
        self.assertIsNone(counter)
        self.assertEqual(validators.records[0].next_counter, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
