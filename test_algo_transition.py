"""Five algorithm moves without a chain reset, applied to account objects.

The move list and ledger numbers are the quantum-migration page's labels for
validator and publisher keys. They are not account transactions and this file
does not claim to have replayed AlphaNet.
"""

import unittest

from algo_transition_model import (
    ALPHANET_FIRST_LEDGER,
    ALPHANET_LAST_LEDGER,
    ALPHANET_MOVES,
    AMENDMENT_FOR,
    FALCON_HEADER,
    FALCON_PUBKEY_LEN,
    FALCON_SIG_LEN,
    KEY_ID_LEN,
    LOCAL_INVALID_SIGNATURE,
    MISSING_KEY_RESULT,
    PUBLISH_NAMES,
    PUBLISHED_FORM_HEADER,
    REFERENCE_HEADER,
    REFERENCE_LEN,
    SIGNED_INPUT,
    TES_RESULT,
    Account,
    Blob,
    Carriage,
    Channel,
    Family,
    Gate,
    Key,
    OpenLedger,
    Policy,
    Reject,
    Slot,
    World,
    carriage_of,
    falcon_signature_accepted,
    field_len,
    pubkey_len,
    reference_bytes,
    signing_key_accepted,
    stored_form,
)


def world_for(gate, policy):
    initial = Key('reg-ed', Family.ED25519, 'rEd')
    claim = Key('claim-ed', Family.ED25519, 'rClaim')
    bob_claim = Key('bob-claim', Family.SECP256K1, 'rBobClaim')
    world = World(
        ALPHANET_FIRST_LEDGER,
        0,
        gate,
        policy,
        (('reg-ed', initial), ('bob-claim', bob_claim)),
        (
            ('alice', Account(regular='reg-ed', signers=('reg-ed',), quorum=1)),
            ('bob', Account(regular='reg-ed')),
        ),
        (),
        'node-secp',
    )
    world = world.create_channel('alice-chan', 'alice', 'bob', claim)
    world = world.create_channel('bob-chan', 'bob', 'alice', bob_claim)
    return world


def run_moves(world):
    """Walk the five page moves, then one SHRINCS attempt marked as next."""
    authority = 'reg-ed'
    secp_ids = []
    for index, (family, close) in enumerate(ALPHANET_MOVES):
        world = world.advance_to(close)
        key = Key('reg-%d-%s' % (index, family.value), family, 'r%d' % index)
        before = world.account('alice')
        claim_before = world.channel('alice-chan').claim_key
        world = world.rotate_regular('alice', key, authority=authority)
        accepted = world.history[-1][4]
        stale = before.regular
        if accepted:
            if family is Family.SECP256K1:
                secp_ids.append(key.key_id)
            authority = key.key_id
        elif world.account('alice') != before:
            raise AssertionError('rejected encoding changed the account')
        signers_before = world.account('alice').signers
        world = world.set_signers('alice', (key,), 1, authority=authority)
        if accepted:
            if world.account('alice').signers != (key.key_id,):
                raise AssertionError('signer list did not follow the new key')
            try:
                world.rotate_regular(
                    'alice',
                    Key('nope-%d' % index, Family.ED25519, 'rNope%d' % index),
                    authority=stale,
                )
            except Reject as exc:
                if str(exc) != 'bad auth':
                    raise
            else:
                raise AssertionError('old regular key still authorized a rotation')
        elif world.account('alice').signers != signers_before or world.history[-1][4]:
            raise AssertionError('rejected signer list was stored')
        if world.channel('alice-chan').claim_key != claim_before:
            raise AssertionError('channel public key changed')
        if world.node_key != 'node-secp':
            raise AssertionError('node key moved with the account key')
        if world.resets != 0:
            raise AssertionError('chain reset')
    world = world.advance_to(ALPHANET_LAST_LEDGER + 1)
    nxt = Key('reg-shrincs', Family.SHRINCS, 'rSh')
    world = world.rotate_regular('alice', nxt, authority=authority)
    return world, secp_ids


class TransitionDrill(unittest.TestCase):
    def test_rippled_gate_accepts_only_the_classical_moves(self):
        world, secp_ids = run_moves(world_for(Gate.RIPPLED, Policy.SURVIVE))
        closes = {ledger for _, ledger in ALPHANET_MOVES}
        move_rows = [
            row for row in world.history if row[1] == 'regular' and row[0] in closes
        ]
        self.assertEqual([row[4] for row in move_rows], [
            False, True, False, True, False,
        ])
        self.assertEqual(len(secp_ids), 2)
        self.assertNotEqual(secp_ids[0], secp_ids[1])
        self.assertFalse(world.history[-1][4])
        self.assertEqual(world.history[-1][3], 'reg-shrincs')
        self.assertEqual(world.ledger, ALPHANET_LAST_LEDGER + 1)
        self.assertEqual(world.resets, 0)
        self.assertNotIn(('reset',), world.history)
        self.assertGreater(world.ledger, ALPHANET_FIRST_LEDGER)
        channel = world.channel('alice-chan')
        self.assertEqual(channel.claim_key, 'claim-ed')
        self.assertEqual(world.key(channel.claim_key).family, Family.ED25519)
        self.assertEqual(pubkey_len(world.key(channel.claim_key).family), 33)
        self.assertTrue(world.claim_authorized('alice-chan', 'claim-ed'))
        self.assertFalse(world.claim_authorized('alice-chan', world.account('alice').regular))
        self.assertEqual(world.node_key, 'node-secp')
        self.assertNotEqual(len(world.regular_account_id('alice')), 33)
        self.assertNotEqual(len(world.regular_account_id('alice')), 49)
        for account_id in world.signer_account_ids('alice'):
            self.assertNotEqual(len(account_id), field_len(Family.ED25519))
            self.assertNotEqual(len(account_id), field_len(Family.SHRINCS))
        self.assertEqual(len(move_rows), 5)

    def test_rejected_family_does_not_retire_a_channel(self):
        world = world_for(Gate.RIPPLED, Policy.RETIRE)
        world = world.advance_to(794_337)
        rejected = Key('reg-mldsa', Family.ML_DSA_44, 'rMl')
        world = world.rotate_regular('alice', rejected, authority='reg-ed')
        self.assertFalse(world.history[-1][4])
        self.assertTrue(world.claim_authorized('alice-chan', 'claim-ed'))
        self.assertEqual(world.account('alice').regular, 'reg-ed')
        accepted = Key('reg-secp', Family.SECP256K1, 'rSecp')
        world = world.advance_to(827_964)
        world = world.rotate_regular('alice', accepted, authority='reg-ed')
        self.assertTrue(world.history[-1][4])
        self.assertFalse(world.claim_authorized('alice-chan', 'claim-ed'))
        self.assertEqual(world.channel('alice-chan').claim_key, 'claim-ed')
        self.assertTrue(world.claim_authorized('bob-chan', 'bob-claim'))
        self.assertEqual(world.resets, 0)

    def test_unrestricted_gate_keeps_the_channel_key_across_all_six(self):
        world, secp_ids = run_moves(world_for(Gate.UNRESTRICTED, Policy.SURVIVE))
        move_rows = [row for row in world.history if row[1] == 'regular']
        self.assertEqual([row[4] for row in move_rows], [True, True, True, True, True, True])
        self.assertEqual(len(secp_ids), 2)
        self.assertEqual(world.key('reg-shrincs').family, Family.SHRINCS)
        self.assertEqual(pubkey_len(Family.SHRINCS), 48)
        self.assertEqual(field_len(Family.SHRINCS), 49)
        self.assertEqual(world.channel('alice-chan').claim_key, 'claim-ed')
        self.assertTrue(world.claim_authorized('alice-chan', 'claim-ed'))
        self.assertNotEqual(world.account('alice').regular, 'claim-ed')
        self.assertEqual(world.ledger, ALPHANET_LAST_LEDGER + 1)
        self.assertEqual(world.resets, 0)
        self.assertEqual(world.node_key, 'node-secp')
        families = []
        for row in move_rows:
            families.append(world.key(row[3]).family)
        self.assertEqual(families, [family for family, _ in ALPHANET_MOVES] + [Family.SHRINCS])
        self.assertEqual(secp_ids[0], 'reg-1-secp256k1')
        self.assertEqual(secp_ids[1], 'reg-3-secp256k1')

    def test_unrestricted_retirement_trips_on_the_first_accepted_move(self):
        world = world_for(Gate.UNRESTRICTED, Policy.RETIRE)
        self.assertTrue(world.claim_authorized('alice-chan', 'claim-ed'))
        world = world.advance_to(794_337)
        world = world.rotate_regular(
            'alice', Key('reg-0-ML-DSA-44', Family.ML_DSA_44, 'r0'), authority='reg-ed',
        )
        self.assertFalse(world.claim_authorized('alice-chan', 'claim-ed'))
        self.assertEqual(world.channel('alice-chan').claim_key, 'claim-ed')
        self.assertTrue(world.claim_authorized('bob-chan', 'bob-claim'))
        self.assertEqual(world.resets, 0)

    def test_shrincs_channel_key_is_rejected_by_the_pinned_gate(self):
        claim = Key('claim-sh', Family.SHRINCS, 'rClaimSh')
        base = world_for(Gate.RIPPLED, Policy.SURVIVE)
        with self.assertRaisesRegex(Reject, 'channel public key rejected'):
            base.create_channel('sh-chan', 'alice', 'bob', claim)
        self.assertFalse(any(cid == 'sh-chan' for cid, _ in base.channels))
        opened = world_for(Gate.UNRESTRICTED, Policy.SURVIVE).create_channel(
            'sh-chan', 'alice', 'bob', claim,
        )
        self.assertEqual(field_len(opened.key('claim-sh').family), 49)
        self.assertEqual(pubkey_len(opened.key('claim-sh').family), 48)
        self.assertTrue(opened.claim_authorized('sh-chan', 'claim-sh'))
        opened = opened.rotate_regular(
            'alice', Key('next-secp', Family.SECP256K1, 'rNext'), authority='reg-ed',
        )
        self.assertEqual(opened.channel('sh-chan').claim_key, 'claim-sh')
        self.assertTrue(opened.claim_authorized('sh-chan', 'claim-sh'))
        self.assertFalse(signing_key_accepted(Family.SHRINCS, Gate.RIPPLED))
        self.assertTrue(signing_key_accepted(Family.SECP256K1, Gate.RIPPLED))

    def test_signer_quorum_and_shared_regular_key(self):
        left = Key('left', Family.ED25519, 'rLeft')
        right = Key('right', Family.SECP256K1, 'rRight')
        claim = Key('claim', Family.ED25519, 'rClaim')
        shared = Key('shared', Family.SECP256K1, 'rShared')
        world = World(
            10, 0, Gate.RIPPLED, Policy.RETIRE,
            (('left', left), ('right', right), ('shared', shared), ('claim', claim)),
            (
                ('alice', Account(regular='shared', signers=('left', 'right'), quorum=2)),
                ('bob', Account(regular='shared')),
            ),
            (),
            'node-secp',
        )
        world = world.create_channel('alice-chan', 'alice', 'bob', claim)
        world = world.create_channel('bob-chan', 'bob', 'alice', Key('bob-claim', Family.ED25519, 'rBobC'))
        replacement = Key('solo', Family.ED25519, 'rSolo')
        with self.assertRaisesRegex(Reject, 'bad auth'):
            world.set_signers('alice', (replacement,), 1, authority=frozenset({'left'}))
        world = world.set_signers(
            'alice', (replacement,), 1, authority=frozenset({'left', 'right'}),
        )
        self.assertEqual(world.signer_account_ids('alice'), ('rSolo',))
        self.assertNotEqual(len('rSolo'), 33)
        self.assertFalse(world.claim_authorized('alice-chan', 'claim'))
        self.assertEqual(world.channel('alice-chan').claim_key, 'claim')
        self.assertTrue(world.claim_authorized('bob-chan', 'bob-claim'))
        self.assertEqual(world.account('bob').regular, 'shared')
        self.assertEqual(world.account('alice').regular, 'shared')

    def test_ledger_cannot_move_backwards(self):
        world = world_for(Gate.RIPPLED, Policy.SURVIVE)
        with self.assertRaisesRegex(Reject, 'ledger must advance'):
            world.advance_to(ALPHANET_FIRST_LEDGER)
        with self.assertRaisesRegex(Reject, 'ledger must advance'):
            world.advance_to(ALPHANET_FIRST_LEDGER - 1)
        nxt = world.advance_to(ALPHANET_FIRST_LEDGER + 1)
        self.assertEqual(nxt.ledger, ALPHANET_FIRST_LEDGER + 1)
        self.assertEqual(nxt.resets, 0)

    def test_channel_object_is_independent_of_signer_list_account_ids(self):
        world = world_for(Gate.RIPPLED, Policy.SURVIVE)
        other = Key('other', Family.SECP256K1, 'rOther')
        world = world.set_signers('alice', (other,), 1, authority='reg-ed')
        self.assertEqual(world.signer_account_ids('alice'), ('rOther',))
        self.assertEqual(world.channel('alice-chan').claim_key, 'claim-ed')
        self.assertTrue(world.claim_authorized('alice-chan', 'claim-ed'))
        self.assertFalse(world.claim_authorized('alice-chan', 'other'))
        self.assertIsInstance(world.channel('alice-chan'), Channel)


class UpstreamKeyCarriage(unittest.TestCase):
    def test_inline_and_published_fields(self):
        self.assertEqual(carriage_of(Family.FALCON_512), Carriage.INLINE)
        self.assertEqual(carriage_of(Family.SHRINCS), Carriage.INLINE)
        self.assertEqual(carriage_of(Family.ML_DSA_44), Carriage.PUBLISHED)
        self.assertEqual(carriage_of(Family.UOV_IP), Carriage.PUBLISHED)
        self.assertEqual(SIGNED_INPUT[Family.FALCON_512], 'raw')
        self.assertEqual(SIGNED_INPUT[Family.SHRINCS], 'sha512-half')
        self.assertEqual((FALCON_HEADER, FALCON_PUBKEY_LEN, FALCON_SIG_LEN), (0x09, 897, 666))
        self.assertTrue(falcon_signature_accepted(666, 'padded'))
        self.assertFalse(falcon_signature_accepted(666, 'compressed'))
        self.assertFalse(falcon_signature_accepted(665, 'padded'))
        for slot in (
            Slot.SIGNING_PUB_KEY,
            Slot.CHANNEL_PUBLIC_KEY,
            Slot.MESSAGE_KEY,
            Slot.MULTISIGN,
            Slot.BATCH,
            Slot.LOAN_SET,
        ):
            self.assertEqual(stored_form(Family.FALCON_512, slot), ('inline', 897))
            self.assertEqual(stored_form(Family.SHRINCS, slot), ('inline', 49))
        for family in (Family.ML_DSA_44, Family.UOV_IP):
            self.assertIsNone(stored_form(family, Slot.CHANNEL_PUBLIC_KEY))
            self.assertIsNone(stored_form(family, Slot.MESSAGE_KEY))
            self.assertEqual(stored_form(family, Slot.SIGNING_PUB_KEY), ('reference', REFERENCE_LEN))
            self.assertEqual(stored_form(family, Slot.REGULAR_KEY), ('key-id', KEY_ID_LEN))
            self.assertEqual(stored_form(family, Slot.SIGNER_LIST), ('key-id', KEY_ID_LEN))
        key_id = bytes(range(20))
        ref = reference_bytes(key_id)
        self.assertEqual(ref[0], REFERENCE_HEADER)
        self.assertEqual(ref[1:], key_id)
        self.assertEqual(len(ref), 21)
        self.assertEqual(PUBLISHED_FORM_HEADER, 0xF0)
        # Names moved. Numeric type codes are not in the model.
        self.assertEqual(PUBLISH_NAMES['8815'], ('PQKeySet', 'PQPublicKey'))
        self.assertEqual(PUBLISH_NAMES['alphanet-shrincs'], PUBLISH_NAMES['8815'])
        self.assertEqual(PUBLISH_NAMES['8825'], ('PublicKeySet', 'PublishedKey'))
        self.assertNotEqual(PUBLISH_NAMES['8815'], PUBLISH_NAMES['8825'])
        self.assertFalse(hasattr(World, 'tx_type'))

    def test_amendment_off_is_not_cached_as_a_bad_signature(self):
        for family in (Family.FALCON_512, Family.SHRINCS):
            with self.subTest(family=family):
                blob = Blob('blob-1', family, b'pay')
                ledger = OpenLedger(sequence=7)
                ledger, result = ledger.submit(blob)
                self.assertEqual(result, LOCAL_INVALID_SIGNATURE)
                self.assertEqual(ledger.sequence, 7)
                self.assertEqual(ledger.bad, frozenset())
                self.assertNotIn(blob.blob_id, ledger.applied)
                ledger = ledger.enable(AMENDMENT_FOR[family])
                ledger, result = ledger.submit(blob)
                self.assertEqual(result, TES_RESULT)
                self.assertEqual(ledger.sequence, 8)
                self.assertEqual(ledger.applied, (blob.blob_id,))

    def test_unpublished_reference_retries_the_same_blob(self):
        body = b'noop'
        for branch, name in MISSING_KEY_RESULT.items():
            with self.subTest(branch=branch):
                blob = Blob('held', Family.UOV_IP, body, key_ref='kid')
                ledger = OpenLedger(sequence=4, missing_name=name)
                # The amendment for a published key is not this test. The
                # signature already exists; the ledger entry does not.
                ledger, result = ledger.submit(blob)
                self.assertEqual(result, name)
                self.assertEqual(ledger.sequence, 4)
                self.assertEqual(ledger.bad, frozenset())
                ledger = ledger.publish('kid')
                ledger, result = ledger.submit(blob)
                self.assertEqual(result, TES_RESULT)
                self.assertEqual(ledger.sequence, 5)
                self.assertEqual(ledger.applied, ('held',))
                self.assertEqual(blob.body, body)

    def test_a_signature_that_does_not_verify_stays_bad(self):
        blob = Blob('forged', Family.FALCON_512, b'nope')
        ledger = OpenLedger(sequence=1).enable(AMENDMENT_FOR[Family.FALCON_512])
        ledger = ledger.remember_bad(blob.blob_id)
        with self.assertRaisesRegex(Reject, 'cached bad signature'):
            ledger.submit(blob)
        self.assertEqual(ledger.sequence, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
