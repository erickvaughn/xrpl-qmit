"""Account-key and payment-channel continuity across algorithm changes.

AlphaNet's five key moves are validator, publisher, and node keys. This model
does not replay those keys and does not reset a chain. It applies the same
"no chain reset" constraint to account RegularKey, SignerList, and PayChannel
objects, which the XRPLF quantum-migration page does not specify.

publicKeyType in XRPLF/rippled at 53ec2bd9 returns a key type only for a
33-byte slice. A 49-byte SHRINCS key field does not pass that check. Sizes
below are the page's published figures, not measurements made here.

Upstream PQ branches, checked separately from that pin, carry keys in two
ways. Falcon (xrplf/falcon at f8b9b53bea) and SHRINCS (xrplf/alphanet-shrincs
at c9e7eeeb5e) put the key inline. Dilithium (PR #8815) and UOV (PR #8825 at
13fdd90817) publish the key once and sign with a 21-byte reference. Channel
and MessageKey fields stay classical for those published keys. Transaction
and ledger type codes are omitted: the names already differ across those
branches.
"""

from dataclasses import dataclass, replace
from enum import Enum
import unittest

RIPPLED_PIN = '53ec2bd9d3279ec8a7704c1c4350f1439be11ac6'
CLASSICAL_FIELD_LEN = 33
SHRINCS_PUBKEY_LEN = 48
SHRINCS_FIELD_LEN = 49

# Page: ledgers ran on from 790,025 at the first Dilithium step to 919,384
# at the last Falcon step. None of the five moves reset the chain.
ALPHANET_FIRST_LEDGER = 790_025
ALPHANET_LAST_LEDGER = 919_384


class Reject(ValueError):
    pass


class Family(Enum):
    ED25519 = 'Ed25519'
    SECP256K1 = 'secp256k1'
    ML_DSA_44 = 'ML-DSA-44'
    UOV_IP = 'UOV-Ip'
    FALCON_512 = 'FALCON-512'
    SHRINCS = 'SHRINCS'


class Gate(Enum):
    """Which public keys an account or channel operation will install.

    RIPPLED is publicKeyType at the pinned commit: 33-byte keys only.
    UNRESTRICTED is a hypothetical gate used to test object continuity if a
    later encoding accepted other lengths. It is not rippled behavior.
    """

    RIPPLED = 'rippled'
    UNRESTRICTED = 'unrestricted'


class Policy(Enum):
    """What a source-account signing change does to an existing channel key.

    SURVIVE is current channel behavior: sfPublicKey is fixed at creation.
    RETIRE is a candidate policy, not an implemented amendment. It stops new
    claim authorization after the source account's signing keys change. The
    channel object remains until something else removes it.
    """

    SURVIVE = 'survive'
    RETIRE = 'retire'


# Public-key sizes from the migration page, 7 December 2026.
# The UOV card marked shown on AlphaNet is OV-Ip. The 5 December timeline
# line says "UOV" and does not repeat the parameter set; the byte length
# below is the card's OV-Ip figure.
PUBKEY_LEN = {
    Family.ED25519: 33,
    Family.SECP256K1: 33,
    Family.ML_DSA_44: 1312,
    Family.UOV_IP: 46591,
    Family.FALCON_512: 897,
    Family.SHRINCS: SHRINCS_PUBKEY_LEN,
}

# On-ledger key-field length where the page states one. ML-DSA, UOV, and
# Falcon figures above are public-key sizes, not an assigned SigningPubKey
# encoding for accounts.
FIELD_LEN = {
    Family.ED25519: CLASSICAL_FIELD_LEN,
    Family.SECP256K1: CLASSICAL_FIELD_LEN,
    Family.SHRINCS: SHRINCS_FIELD_LEN,
}

# Five validator/publisher moves. Close ledgers are the page's "last step
# closed" figures. SHRINCS is described as next, not as a completed move.
# The public server node key stayed secp256k1 on the last two moves.
ALPHANET_MOVES = (
    (Family.ML_DSA_44, 794_337),
    (Family.SECP256K1, 827_964),
    (Family.UOV_IP, 849_521),
    (Family.SECP256K1, 902_757),
    (Family.FALCON_512, 919_384),
)
NODE_KEY_STAYED_SECP256K1 = (
    (Family.SECP256K1, 902_757),
    (Family.SECP256K1, 919_384),
)


def signing_key_accepted(family, gate=Gate.RIPPLED):
    """True when this gate will install `family` as an account signing key.

    At the pinned commit the deciding check is the 33-byte publicKeyType
    length. Families with no stated XRPL account key-field length are
    rejected under that gate rather than assigned an invented width.
    """
    if not isinstance(family, Family):
        raise Reject('unknown family')
    if gate is Gate.UNRESTRICTED:
        return True
    if gate is not Gate.RIPPLED:
        raise Reject('unknown gate')
    return FIELD_LEN.get(family) == CLASSICAL_FIELD_LEN


def pubkey_len(family):
    if family not in PUBKEY_LEN:
        raise Reject('unknown family')
    return PUBKEY_LEN[family]


def field_len(family):
    """Stated XRPL key-field length, or None when the page does not give one."""
    if not isinstance(family, Family):
        raise Reject('unknown family')
    return FIELD_LEN.get(family)


@dataclass(frozen=True)
class Key:
    key_id: str
    family: Family
    account_id: str

    def __post_init__(self):
        if not isinstance(self.family, Family):
            raise Reject('unknown family')
        if not self.key_id or not self.account_id or self.key_id == self.account_id:
            raise Reject('key id and account id must both be set and distinct')


@dataclass(frozen=True)
class Account:
    """RegularKey and SignerList store account ids, not raw public keys."""

    regular: str | None
    signers: tuple = ()
    quorum: int = 0
    master_disabled: bool = False

    def __post_init__(self):
        if type(self.quorum) is not int or self.quorum < 0:
            raise Reject('invalid quorum')
        if self.signers and (self.quorum < 1 or self.quorum > len(self.signers)):
            raise Reject('invalid quorum')
        if not self.signers and self.quorum != 0:
            raise Reject('invalid quorum')


@dataclass(frozen=True)
class Channel:
    channel_id: str
    source: str
    destination: str
    claim_key: str
    claims_allowed: bool


def _get(pairs, key):
    for k, value in pairs:
        if k == key:
            return value
    raise Reject('missing')


def _put(pairs, key, value):
    if any(k == key for k, _ in pairs):
        return tuple((k, value if k == key else v) for k, v in pairs)
    return pairs + ((key, value),)


@dataclass(frozen=True)
class World:
    ledger: int
    resets: int
    gate: Gate
    policy: Policy
    keys: tuple
    accounts: tuple
    channels: tuple
    node_key: str
    history: tuple = ()

    def __post_init__(self):
        if type(self.ledger) is not int or self.ledger < 0:
            raise Reject('invalid ledger')
        if type(self.resets) is not int or self.resets < 0:
            raise Reject('invalid reset count')
        if not isinstance(self.gate, Gate) or not isinstance(self.policy, Policy):
            raise Reject('invalid world')

    def key(self, key_id):
        return _get(self.keys, key_id)

    def account(self, name):
        return _get(self.accounts, name)

    def channel(self, channel_id):
        return _get(self.channels, channel_id)

    def advance_to(self, ledger):
        if type(ledger) is not int or ledger <= self.ledger:
            raise Reject('ledger must advance')
        return replace(self, ledger=ledger)

    def reset_chain(self):
        """Drop channels and restart the index. The AlphaNet analogy must not call this."""
        return replace(self, ledger=0, resets=self.resets + 1, channels=(), history=self.history + (('reset',),))

    def _auth_ok(self, account, authority):
        acct = self.account(account)
        if authority == 'master':
            return not acct.master_disabled
        if isinstance(authority, str):
            if acct.regular == authority:
                return True
            return acct.quorum == 1 and authority in acct.signers
        if isinstance(authority, frozenset):
            return (
                acct.quorum >= 1
                and authority <= set(acct.signers)
                and len(authority) >= acct.quorum
            )
        return False

    def _require_auth(self, account, authority):
        if not self._auth_ok(account, authority):
            raise Reject('bad auth')

    def _store_key(self, key):
        if any(key_id == key.key_id for key_id, _ in self.keys):
            existing = _get(self.keys, key.key_id)
            if existing != key:
                raise Reject('key id already used')
            return self.keys
        return _put(self.keys, key.key_id, key)

    def _retire_source(self, account):
        if self.policy is not Policy.RETIRE:
            return self.channels
        updated = []
        for channel_id, channel in self.channels:
            if channel.source == account:
                channel = replace(channel, claims_allowed=False)
            updated.append((channel_id, channel))
        return tuple(updated)

    def rotate_regular(self, account, key, *, authority):
        """Attempt SetRegularKey. A rejected encoding leaves the account unchanged."""
        if not isinstance(key, Key):
            raise Reject('missing key')
        self._require_auth(account, authority)
        accepted = signing_key_accepted(key.family, self.gate)
        history = self.history + ((self.ledger, 'regular', account, key.key_id, accepted),)
        if not accepted:
            return replace(self, history=history)
        if self.account(account).regular == key.key_id:
            raise Reject('rotation requires a new key')
        keys = self._store_key(key)
        acct = replace(self.account(account), regular=key.key_id)
        return replace(
            self,
            keys=keys,
            accounts=_put(self.accounts, account, acct),
            channels=self._retire_source(account),
            history=history,
        )

    def set_signers(self, account, keys, quorum, *, authority):
        """Replace the signer list. One rejected entry rejects the whole list."""
        if not keys or type(quorum) is not int or not 1 <= quorum <= len(keys):
            raise Reject('invalid quorum')
        if len({key.key_id for key in keys}) != len(keys):
            raise Reject('duplicate signer')
        self._require_auth(account, authority)
        accepted = all(signing_key_accepted(key.family, self.gate) for key in keys)
        history = self.history + ((
            self.ledger,
            'signers',
            account,
            ','.join(key.key_id for key in keys),
            accepted,
        ),)
        if not accepted:
            return replace(self, history=history)
        drafted = self
        for key in keys:
            drafted = replace(drafted, keys=drafted._store_key(key))
        acct = replace(
            self.account(account),
            signers=tuple(key.key_id for key in keys),
            quorum=quorum,
        )
        return replace(
            drafted,
            accounts=_put(self.accounts, account, acct),
            channels=drafted._retire_source(account),
            history=history,
        )

    def create_channel(self, channel_id, source, destination, claim_key):
        if not isinstance(claim_key, Key):
            raise Reject('missing key')
        if any(cid == channel_id for cid, _ in self.channels):
            raise Reject('duplicate channel')
        self.account(source)
        if not signing_key_accepted(claim_key.family, self.gate):
            raise Reject('channel public key rejected')
        keys = self.keys
        if any(key_id == claim_key.key_id for key_id, _ in keys):
            if _get(keys, claim_key.key_id) != claim_key:
                raise Reject('key id already used')
        else:
            keys = _put(keys, claim_key.key_id, claim_key)
        channel = Channel(channel_id, source, destination, claim_key.key_id, True)
        history = self.history + ((self.ledger, 'channel', source, claim_key.key_id, True),)
        return replace(
            self,
            keys=keys,
            channels=self.channels + ((channel_id, channel),),
            history=history,
        )

    def claim_authorized(self, channel_id, key_id):
        channel = self.channel(channel_id)
        return channel.claims_allowed and channel.claim_key == key_id

    def regular_account_id(self, account):
        """Account id a RegularKey field would store, not the raw public key."""
        key_id = self.account(account).regular
        if key_id is None:
            return None
        return self.key(key_id).account_id

    def signer_account_ids(self, account):
        return tuple(self.key(key_id).account_id for key_id in self.account(account).signers)

    def disable_master(self, account, *, authority):
        self._require_auth(account, authority)
        acct = replace(self.account(account), master_disabled=True)
        return replace(self, accounts=_put(self.accounts, account, acct))


class Carriage(Enum):
    """How an upstream PQ branch carries a public key.

    Classical and the inline PQ algorithms put the key bytes on the
    signature. Dilithium and UOV publish the key once and sign with a
    short reference. Transaction and ledger type codes are not stored:
    PQKeySet/PQPublicKey on PR #8815 and on xrplf/alphanet-shrincs are
    already PublicKeySet/PublishedKey on PR #8825 at 13fdd90817.
    """

    CLASSICAL = 'classical'
    INLINE = 'inline'
    PUBLISHED = 'published'


class Slot(Enum):
    SIGNING_PUB_KEY = 'SigningPubKey'
    CHANNEL_PUBLIC_KEY = 'sfPublicKey'
    MESSAGE_KEY = 'sfMessageKey'
    MULTISIGN = 'multisign'
    BATCH = 'batch'
    LOAN_SET = 'loanSet'
    REGULAR_KEY = 'SetRegularKey'
    SIGNER_LIST = 'SignerList'


# Commits checked for these constants. Not transaction type codes.
FALCON_COMMIT = 'f8b9b53bea'
SHRINCS_COMMIT = 'c9e7eeeb5e'
UOV_COMMIT = '13fdd90817'
FALCON_HEADER = 0x09
FALCON_PUBKEY_LEN = 897
FALCON_SIG_LEN = 666
REFERENCE_HEADER = 0xF1
PUBLISHED_FORM_HEADER = 0xF0
KEY_ID_LEN = 20
REFERENCE_LEN = 21
LOCAL_INVALID_SIGNATURE = 'invalid-signature-local'
TES_RESULT = 'tes'
# Same retry, two names. #8825 uses the first; alphanet-shrincs uses the second.
MISSING_KEY_RESULT = {
    'uov-13fdd90817': 'terNO_PUBLISHED_KEY',
    'alphanet-shrincs-c9e7eeeb5e': 'terNO_PQ_KEY',
}
# Names of the publish transaction and the ledger entry. Numbers omitted.
PUBLISH_NAMES = {
    '8815': ('PQKeySet', 'PQPublicKey'),
    'alphanet-shrincs': ('PQKeySet', 'PQPublicKey'),
    '8825': ('PublicKeySet', 'PublishedKey'),
}

CARRIAGE = {
    Family.ED25519: Carriage.CLASSICAL,
    Family.SECP256K1: Carriage.CLASSICAL,
    Family.FALCON_512: Carriage.INLINE,
    Family.SHRINCS: Carriage.INLINE,
    Family.ML_DSA_44: Carriage.PUBLISHED,
    Family.UOV_IP: Carriage.PUBLISHED,
}

# What the signature covers. Falcon's verify passes the message through.
# SHRINCS verification on c9e7eeeb5e hashes SHA512-Half first.
SIGNED_INPUT = {
    Family.FALCON_512: 'raw',
    Family.SHRINCS: 'sha512-half',
}

AMENDMENT_FOR = {
    Family.FALCON_512: 'featureQuantumFalcon',
    Family.SHRINCS: 'featureQuantumShrincs',
}

INLINE_SLOTS = (
    Slot.SIGNING_PUB_KEY,
    Slot.CHANNEL_PUBLIC_KEY,
    Slot.MESSAGE_KEY,
    Slot.MULTISIGN,
    Slot.BATCH,
    Slot.LOAN_SET,
)
# Published-once account signatures checked here. Channel and MessageKey
# are absent on purpose: those fields stay classical.
PUBLISHED_SLOTS = (
    Slot.SIGNING_PUB_KEY,
    Slot.REGULAR_KEY,
    Slot.SIGNER_LIST,
)


def carriage_of(family):
    if family not in CARRIAGE:
        raise Reject('unknown family')
    return CARRIAGE[family]


def falcon_signature_accepted(length, form):
    """Only the 666-byte padded form. The compressed form is rejected.

    xrplf/falcon at f8b9b53bea rejects it so one signature cannot be
    rewritten into another transaction id.
    """
    return length == FALCON_SIG_LEN and form == 'padded'


def stored_form(family, slot):
    """Bytes a field holds, or None when that field rejects the family.

    Return is (kind, length). Length None means an account id, which is
    not the raw public key. A published key's SetRegularKey and
    SignerList entries are the 20-byte key id. Its SigningPubKey is the
    21-byte reference 0xF1 || keyId.
    """
    if not isinstance(slot, Slot):
        raise Reject('unknown slot')
    kind = carriage_of(family)
    if kind is Carriage.CLASSICAL:
        if slot in (Slot.REGULAR_KEY, Slot.SIGNER_LIST):
            return ('account-id', None)
        return ('inline', CLASSICAL_FIELD_LEN)
    if kind is Carriage.INLINE:
        if slot not in INLINE_SLOTS:
            return None
        if family is Family.FALCON_512:
            return ('inline', FALCON_PUBKEY_LEN)
        if family is Family.SHRINCS:
            return ('inline', SHRINCS_FIELD_LEN)
        raise Reject('unknown inline family')
    if slot not in PUBLISHED_SLOTS:
        return None
    if slot is Slot.SIGNING_PUB_KEY:
        return ('reference', REFERENCE_LEN)
    return ('key-id', KEY_ID_LEN)


def reference_bytes(key_id):
    """21-byte account reference: 0xF1 and a 20-byte key id."""
    if not isinstance(key_id, bytes) or len(key_id) != KEY_ID_LEN:
        raise Reject('key id is 20 bytes')
    return bytes((REFERENCE_HEADER,)) + key_id


@dataclass(frozen=True)
class Blob:
    """One signed transaction blob. Resubmitting it does not re-sign."""

    blob_id: str
    family: Family
    body: bytes
    key_ref: str | None = None

    def __post_init__(self):
        if not self.blob_id or not isinstance(self.body, bytes) or not self.body:
            raise Reject('invalid blob')
        if carriage_of(self.family) is Carriage.PUBLISHED and not self.key_ref:
            raise Reject('published key needs a reference')


@dataclass(frozen=True)
class OpenLedger:
    """Amendment and published-key retries. No transaction type code.

    A PQ signature refused because its amendment is off is not remembered
    as a bad signature. A reference to a key that is not published yet is
    not remembered as a bad signature either. The same blob applies once
    the amendment is on, or once the key is published.
    """

    sequence: int
    amendments: frozenset = frozenset()
    published: frozenset = frozenset()
    bad: frozenset = frozenset()
    applied: tuple = ()
    missing_name: str = 'terNO_PUBLISHED_KEY'

    def __post_init__(self):
        if type(self.sequence) is not int or self.sequence < 0:
            raise Reject('invalid sequence')
        if self.missing_name not in MISSING_KEY_RESULT.values():
            raise Reject('unknown missing-key result')

    def enable(self, amendment):
        return replace(self, amendments=self.amendments | frozenset((amendment,)))

    def publish(self, key_ref):
        return replace(self, published=self.published | frozenset((key_ref,)))

    def remember_bad(self, blob_id):
        """A signature that does not verify. Distinct from the two retries."""
        return replace(self, bad=self.bad | frozenset((blob_id,)))

    def submit(self, blob):
        if blob.blob_id in self.bad:
            raise Reject('signature refused permanently')
        if blob.family in AMENDMENT_FOR and AMENDMENT_FOR[blob.family] not in self.amendments:
            return self, LOCAL_INVALID_SIGNATURE
        if blob.key_ref is not None and blob.key_ref not in self.published:
            return self, self.missing_name
        return (
            replace(self, sequence=self.sequence + 1, applied=self.applied + (blob.blob_id,)),
            TES_RESULT,
        )


def alphanet_rows_are_consistent():
    """Page facts used as labels. This does not recompute AlphaNet."""
    if len(ALPHANET_MOVES) != 5:
        return False
    families = tuple(family for family, _ in ALPHANET_MOVES)
    if Family.SHRINCS in families:
        return False
    if families != (
        Family.ML_DSA_44,
        Family.SECP256K1,
        Family.UOV_IP,
        Family.SECP256K1,
        Family.FALCON_512,
    ):
        return False
    ledgers = tuple(ledger for _, ledger in ALPHANET_MOVES)
    if ledgers != tuple(sorted(ledgers)) or len(set(ledgers)) != 5:
        return False
    if not ALPHANET_FIRST_LEDGER < ledgers[0] < ledgers[-1] == ALPHANET_LAST_LEDGER:
        return False
    if NODE_KEY_STAYED_SECP256K1 != (
        (Family.SECP256K1, ledgers[3]),
        (Family.SECP256K1, ledgers[4]),
    ):
        return False
    return True


class Tests(unittest.TestCase):
    def test_page_labels_and_encoding_boundary(self):
        self.assertTrue(alphanet_rows_are_consistent())
        self.assertEqual(len(ALPHANET_MOVES), 5)
        self.assertEqual(pubkey_len(Family.SHRINCS), 48)
        self.assertEqual(field_len(Family.SHRINCS), 49)
        self.assertEqual(field_len(Family.ED25519), 33)
        self.assertEqual(field_len(Family.SECP256K1), 33)
        for family in (Family.ML_DSA_44, Family.UOV_IP, Family.FALCON_512):
            self.assertIsNone(field_len(family))
            self.assertGreater(pubkey_len(family), 33)
        for family in Family:
            accepted = signing_key_accepted(family, Gate.RIPPLED)
            self.assertEqual(accepted, field_len(family) == 33)
            self.assertTrue(signing_key_accepted(family, Gate.UNRESTRICTED))
        self.assertTrue(signing_key_accepted(Family.ED25519))
        self.assertTrue(signing_key_accepted(Family.SECP256K1))
        self.assertFalse(signing_key_accepted(Family.SHRINCS))

    def test_channel_key_is_not_rewritten_by_an_accepted_rotation(self):
        claim = Key('claim', Family.ED25519, 'rClaim')
        regular = Key('reg', Family.ED25519, 'rReg')
        world = World(
            1, 0, Gate.RIPPLED, Policy.SURVIVE, (),
            (('alice', Account(regular=None)),), (), 'node-secp',
        )
        world = world.create_channel('chan', 'alice', 'bob', claim)
        world = world.rotate_regular('alice', regular, authority='master')
        channel = world.channel('chan')
        self.assertEqual(channel.claim_key, 'claim')
        self.assertEqual(world.key('claim').family, Family.ED25519)
        self.assertEqual(pubkey_len(world.key('claim').family), 33)
        self.assertEqual(world.account('alice').regular, 'reg')
        self.assertEqual(world.regular_account_id('alice'), 'rReg')
        self.assertNotEqual(len(world.regular_account_id('alice')), field_len(Family.ED25519))
        self.assertTrue(world.claim_authorized('chan', 'claim'))
        self.assertFalse(world.claim_authorized('chan', 'reg'))
        self.assertNotEqual(world.account('alice').regular, channel.claim_key)

    def test_master_disable_follows_the_current_regular_key(self):
        first = Key('old', Family.SECP256K1, 'rOld')
        second = Key('new', Family.SECP256K1, 'rNew')
        world = World(
            1, 0, Gate.RIPPLED, Policy.SURVIVE, (),
            (('alice', Account(regular=None)),), (), 'node-secp',
        )
        world = world.rotate_regular('alice', first, authority='master')
        world = world.disable_master('alice', authority='old')
        with self.assertRaisesRegex(Reject, 'bad auth'):
            world.rotate_regular('alice', second, authority='master')
        world = world.rotate_regular('alice', second, authority='old')
        with self.assertRaisesRegex(Reject, 'bad auth'):
            world.rotate_regular(
                'alice', Key('third', Family.ED25519, 'rThird'), authority='old',
            )
        self.assertEqual(world.account('alice').regular, 'new')
        self.assertTrue(world.account('alice').master_disabled)

    def test_reset_drops_channels_and_is_not_the_default(self):
        claim = Key('claim', Family.ED25519, 'rClaim')
        world = World(
            ALPHANET_FIRST_LEDGER, 0, Gate.RIPPLED, Policy.SURVIVE, (),
            (('alice', Account(regular=None)),), (), 'node-secp',
        )
        world = world.create_channel('chan', 'alice', 'bob', claim)
        self.assertEqual(world.resets, 0)
        wiped = world.reset_chain()
        self.assertEqual(wiped.resets, 1)
        self.assertEqual(wiped.channels, ())
        self.assertEqual(wiped.ledger, 0)
        self.assertEqual(world.resets, 0)
        self.assertEqual(world.channel('chan').claim_key, 'claim')
        with self.assertRaises(Reject):
            wiped.channel('chan')


if __name__ == '__main__':
    unittest.main(verbosity=2)
