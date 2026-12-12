"""SHRINCS signer-state model for XRPL. No cryptography, network, or rippled.

The stateful counter is off-ledger signer state. SHRINCS verification cannot
see that two signatures reused one counter. This model can, because it keeps
the signer's record. It does not implement FXMSS, SLH-DSA, or a ledger.

Spec rules below are from SHRINCS.md v0.2.0, "On Managing State" and the
signature-size table. XRPL sequence, ticket, and claim behavior is modeled
separately and is not a rule stated by that specification.
"""

from dataclasses import dataclass, replace
from enum import Enum
import unittest

# SHRINCS.md v0.2.0 sizes. This model does not compute signature bytes.
PUBKEY_LEN = 48
XRPL_KEY_FIELD_LEN = 49
# xrplf/alphanet-shrincs at c9e7eeeb5e: header 0xF7, then the 48-byte key.
SHRINCS_HEADER = 0xF7
STATEFUL_SIG_MIN = 548
STATEFUL_SIG_MAX = 4619
STATELESS_SIG_LEN = 5777
STATELESS_BUDGET = 2**40
# UXMSS depth 31 and depth 255 in the spec's key-generation table.
UNBALANCED_BUDGETS = (32, 256)
# Same commit, shrincs.h: account keys are unbalanced depth 31 (32 stateful
# signatures). Validator signing keys are depth 0 (no stateful signature).
# The shape byte is stored, not interpreted beyond these two constants.
XRPL_ACCOUNT_STRUCTURE = (0x00, 0x1F)
XRPL_VALIDATOR_STRUCTURE = (0x00, 0x00)
XRPL_ACCOUNT_BUDGET = 32
XRPL_VALIDATOR_BUDGET = 0


class Reject(ValueError):
    pass


class Component(Enum):
    STATEFUL = 'fxmss'
    STATELESS = 'slh-dsa'


class Health(Enum):
    SOUND = 'sound'
    UNCERTAIN = 'uncertain'
    COMPROMISED = 'compromised'
    RETIRED = 'retired'


class ResultClass(Enum):
    """XRPL transaction result classes that matter for Sequence.

    tes and tec are included in a ledger and consume a sequence or a ticket.
    tem, tef, and ter are not included. expired is LastLedgerSequence passing
    with the transaction absent from the ledger. replaced is a fee-bumped
    attempt discarded from the open ledger, still unincluded.
    """

    TES = 'tes'
    TEC = 'tec'
    TEM = 'tem'
    TEF = 'tef'
    TER = 'ter'
    EXPIRED = 'expired'
    REPLACED = 'replaced'


INCLUDED = frozenset((ResultClass.TES, ResultClass.TEC))
UNINCLUDED = frozenset((
    ResultClass.TEM,
    ResultClass.TEF,
    ResultClass.TER,
    ResultClass.EXPIRED,
    ResultClass.REPLACED,
))


def signature_size_bounds(component):
    """Inclusive byte range from the spec. Not an encoding of a real signature."""
    if component is Component.STATEFUL:
        return (STATEFUL_SIG_MIN, STATEFUL_SIG_MAX)
    if component is Component.STATELESS:
        return (STATELESS_SIG_LEN, STATELESS_SIG_LEN)
    raise Reject('unknown component')


def xrpl_key_field_len(public_key):
    """49-byte field: header 0xF7 plus the 48-byte SHRINCS key.

    The migration page states the length. xrplf/alphanet-shrincs at
    c9e7eeeb5e assigns the header. rippled at 53ec2bd9 does not accept
    this length; see algo_transition_model.signing_key_accepted.
    """
    if not isinstance(public_key, bytes) or len(public_key) != PUBKEY_LEN:
        raise Reject('SHRINCS public key is 48 bytes')
    return XRPL_KEY_FIELD_LEN


def xrpl_shrincs_key(public_key):
    """49-byte inline public key used on xrplf/alphanet-shrincs."""
    if not isinstance(public_key, bytes) or len(public_key) != PUBKEY_LEN:
        raise Reject('SHRINCS public key is 48 bytes')
    return bytes((SHRINCS_HEADER,)) + public_key


def structure_budget(structure):
    """Stateful budget of an XRPL role structure from shrincs.h.

    Other shapes are rejected here. SHRINCS.md's depth-255 tree (256
    signatures) is still a spec example; it is not one of these two roles.
    """
    if structure == XRPL_ACCOUNT_STRUCTURE:
        return XRPL_ACCOUNT_BUDGET
    if structure == XRPL_VALIDATOR_STRUCTURE:
        return XRPL_VALIDATOR_BUDGET
    raise Reject('not an XRPL SHRINCS role structure')


def sequence_as_counter(sequence):
    """Broken binding: treat an account Sequence as the SHRINCS counter.

    Tests pass this into audit() to show the collision. A correct signer does
    not call it.
    """
    if type(sequence) is not int or sequence < 0:
        raise Reject('invalid sequence')
    return sequence


def record_use(issued, counter, message, *, replay_ok=True):
    """Fold one stateful use into an ordered (counter, message) table.

    A gap burns the skipped counters. The same counter with the same message
    is a second observation of one signature when replay_ok is set. Any other
    reuse or a backward counter is rejected. Stateless uses are not recorded
    here; they have no counter.
    """
    if type(counter) is not int or counter < 0:
        raise Reject('invalid counter')
    if not isinstance(message, bytes) or not message:
        raise Reject('invalid message')
    table = dict(issued)
    if counter in table:
        prev = table[counter]
        if prev is None or prev != message or not replay_ok:
            raise Reject('counter reuse')
        return issued
    high = max((c for c, _ in issued), default=-1)
    if counter < high:
        raise Reject('counter decreased')
    updated = list(issued)
    known = {c for c, _ in updated}
    for skipped in range(high + 1, counter):
        if skipped not in known:
            updated.append((skipped, None))
    updated.append((counter, message))
    return tuple(updated)


def audit(uses):
    """Raise Reject if any key reuses a stateful counter on two messages.

    `uses` is (key_id, counter or None, message). None is a stateless use and
    is ignored. Duplicate observations of one stateful signature are allowed.
    """
    by_key = {}
    for key_id, counter, message in uses:
        if counter is None:
            continue
        by_key[key_id] = record_use(by_key.get(key_id, ()), counter, message)
    return by_key


def verifier_accepts(sig, message, public_key):
    """Structural check a verifier can do without signer state.

    This is not shrincs_verify. It does not hash, and it does not look at any
    other signature. Counter reuse is therefore invisible here.
    """
    if not isinstance(public_key, bytes) or len(public_key) != PUBKEY_LEN:
        return False
    if sig.public_key != public_key or sig.message != message:
        return False
    if sig.component is Component.STATELESS:
        return sig.counter is None
    return sig.component is Component.STATEFUL and type(sig.counter) is int


def verifier_sees_reuse(sigs):
    """SHRINCS verification has no counter-reuse check. Always false."""
    return False


@dataclass(frozen=True)
class Sig:
    key_id: str
    public_key: bytes
    component: Component
    message: bytes
    counter: int | None

    def __post_init__(self):
        if not isinstance(self.public_key, bytes) or len(self.public_key) != PUBKEY_LEN:
            raise Reject('invalid public key')
        if not isinstance(self.message, bytes) or not self.message:
            raise Reject('invalid message')
        if self.component is Component.STATELESS:
            if self.counter is not None:
                raise Reject('stateless signature has no counter')
        elif self.component is Component.STATEFUL:
            if type(self.counter) is not int or self.counter < 0:
                raise Reject('invalid counter')
        else:
            raise Reject('unknown component')


@dataclass(frozen=True)
class Signer:
    """One SHRINCS key and its off-ledger counter.

    `counter` is the next stateful index (signatures already issued, plus any
    indexes burned by a crash after persist). `persisted` is the durable copy
    of that next index. `reserved` is set by persist() and cleared by signing,
    so the signature is computed only after the durable update.
    `issued` stores (counter, message) for real signatures and (counter, None)
    for burned gaps. The ledger never holds these fields.
    """

    key_id: str
    public_key: bytes
    budget: int
    counter: int = 0
    persisted: int = 0
    reserved: int | None = None
    exhaustion_recorded: bool = False
    health: Health = Health.SOUND
    holder: str | None = None
    issued: tuple = ()
    stateless_count: int = 0

    def __post_init__(self):
        if not self.key_id or not isinstance(self.public_key, bytes):
            raise Reject('invalid key')
        if len(self.public_key) != PUBKEY_LEN:
            raise Reject('invalid public key')
        if type(self.budget) is not int or self.budget < 1:
            raise Reject('invalid budget')
        if type(self.counter) is not int or not 0 <= self.counter <= self.budget:
            raise Reject('invalid counter')
        if type(self.persisted) is not int or not 0 <= self.persisted <= self.budget:
            raise Reject('invalid counter')
        if self.reserved is not None and (
            type(self.reserved) is not int or not 0 <= self.reserved < self.budget
        ):
            raise Reject('invalid counter')
        if not isinstance(self.health, Health):
            raise Reject('invalid health')
        if type(self.stateless_count) is not int or self.stateless_count < 0:
            raise Reject('invalid stateless count')

    def open_on(self, device):
        """In-process single-holder guard. A second process that loads the
        same stored counter does not see this field; see the split tests.
        """
        if not isinstance(device, str) or not device:
            raise Reject('missing device')
        if self.holder not in (None, device):
            raise Reject('concurrent signing')
        return replace(self, holder=device)

    def persist(self):
        """Durable update that must happen before an FXMSS signature is computed."""
        if self.health is not Health.SOUND:
            raise Reject('persist refused')
        if self.reserved is not None:
            raise Reject('signature pending for reserved counter')
        if self.counter >= self.budget:
            raise Reject('stateful budget exhausted')
        last = self.counter + 1 == self.budget
        if last:
            # Record exhaustion before signing with the last usable counter.
            return replace(
                self,
                exhaustion_recorded=True,
                persisted=self.budget,
                reserved=self.counter,
            )
        return replace(self, persisted=self.counter + 1, reserved=self.counter)

    def load(self):
        """Restart from durable storage.

        A counter that was persisted and not signed is skipped. Skipping is
        safe. Restoring an older counter is not, and this method does not.
        """
        if self.health is not Health.SOUND:
            return replace(self, reserved=None)
        return replace(
            self,
            counter=self.persisted,
            reserved=None,
            exhaustion_recorded=self.exhaustion_recorded or self.persisted >= self.budget,
        )

    def sign_stateful(self, message):
        if self.health is not Health.SOUND:
            raise Reject('stateful signing refused')
        if self.reserved != self.counter:
            raise Reject('persist before sign')
        if self.counter >= self.budget:
            raise Reject('stateful budget exhausted')
        if self.counter + 1 == self.budget and not self.exhaustion_recorded:
            raise Reject('record exhaustion before last stateful signature')
        issued = record_use(self.issued, self.counter, message, replay_ok=False)
        sig = Sig(self.key_id, self.public_key, Component.STATEFUL, message, self.counter)
        return replace(self, counter=self.counter + 1, reserved=None, issued=issued), sig

    def sign_stateless(self, message):
        if self.health in (Health.COMPROMISED, Health.RETIRED):
            raise Reject('signing refused')
        if self.stateless_count >= STATELESS_BUDGET:
            raise Reject('stateless budget exhausted')
        if not isinstance(message, bytes) or not message:
            raise Reject('invalid message')
        sig = Sig(self.key_id, self.public_key, Component.STATELESS, message, None)
        return replace(self, stateless_count=self.stateless_count + 1), sig

    def sign(self, message, component=None):
        """Choose the stateful path only while state is sound and budget remains."""
        use_state = component is Component.STATEFUL or (
            component is None
            and self.health is Health.SOUND
            and self.counter < self.budget
        )
        if component is Component.STATELESS:
            use_state = False
        if use_state:
            if self.health is not Health.SOUND:
                raise Reject('stateful signing refused')
            return self.persist().sign_stateful(message)
        if component is Component.STATEFUL:
            raise Reject('stateful signing refused')
        return self.sign_stateless(message)

    def sign_forgetting_persist(self, message):
        """Signature bytes with no durable counter update.

        The returned signer is unchanged, as if the process died before
        persist. The signature is still in the caller's hands. A later sign
        reuses the counter. audit() can see both signatures; the signer
        object cannot, because it never stored the first use.
        """
        if self.health is not Health.SOUND:
            raise Reject('stateful signing refused')
        if self.counter >= self.budget:
            raise Reject('stateful budget exhausted')
        if not isinstance(message, bytes) or not message:
            raise Reject('invalid message')
        sig = Sig(self.key_id, self.public_key, Component.STATEFUL, message, self.counter)
        return self, sig

    def mark_uncertain(self):
        """Lost, restored-from-seed, or shared state. Stateful path stops."""
        if self.health is Health.RETIRED:
            raise Reject('retired')
        return replace(self, health=Health.UNCERTAIN, reserved=None)

    def mark_compromised(self):
        """Secret may be known. Both paths use that secret, so both stop."""
        if self.health is Health.RETIRED:
            raise Reject('retired')
        return replace(self, health=Health.COMPROMISED, reserved=None)

    def naive_rollback(self):
        """Wrong restore: counter returns to 0 and the issued record is dropped.

        SHRINCS.md says a state counter must not be restored from backup.
        This method exists so tests can show the collision. It is not a
        supported signer operation.
        """
        return replace(
            self,
            counter=0,
            persisted=0,
            reserved=None,
            exhaustion_recorded=False,
            issued=(),
            health=Health.SOUND,
        )

    def retire_for(self, key_id, public_key, budget):
        """Stop using this secret and return (retired_old, fresh_new).

        Uncertain state does not require this. The spec requires the stateless
        path under the same public key. Retirement is the operator action when
        that secret will not be used again. Compromise requires it here,
        because the stateless path does not change the secret.
        """
        if self.health is Health.RETIRED:
            raise Reject('already retired')
        if key_id == self.key_id or public_key == self.public_key:
            raise Reject('rotation requires a new key')
        old = replace(self, health=Health.RETIRED, reserved=None)
        return old, Signer(key_id, public_key, budget)


@dataclass(frozen=True)
class Acct:
    sequence: int
    tickets: frozenset = frozenset()
    regular_key: str | None = None
    signers: tuple = ()

    def __post_init__(self):
        if type(self.sequence) is not int or self.sequence < 0:
            raise Reject('invalid sequence')
        if any(type(t) is not int or t <= 0 for t in self.tickets):
            raise Reject('invalid ticket')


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
class OpenTx:
    account: str
    sequence: int
    ticket: int | None
    fee: int
    body: bytes


@dataclass(frozen=True)
class Ledger:
    """Account nonces and tickets only. There is no SHRINCS counter field.

    One call applies one named result. This is not CanonicalTXSet and it does
    not reorder transactions. The native PayChan patch closes the ledger when
    salted account order would otherwise change a result.
    """

    index: int
    accounts: tuple
    open_tx: tuple = ()

    def __post_init__(self):
        if type(self.index) is not int or self.index < 0:
            raise Reject('invalid ledger')
        if 'counter' in self.__dataclass_fields__:
            raise Reject('ledger must not store a SHRINCS counter')

    def account(self, name):
        return _get(self.accounts, name)

    def _put_account(self, name, acct):
        return replace(self, accounts=_put(self.accounts, name, acct))

    def close(self):
        return replace(self, index=self.index + 1)

    def create_tickets(self, account, count, *, sequence, fee):
        """TicketCreate as in rippled 53ec2bd9 doApply.

        The transaction machinery has already incremented Sequence once before
        tickets are numbered, so tickets are sequence+1 .. sequence+count and
        the account Sequence becomes sequence+1+count. The TicketCreate
        transaction's own Sequence field is `sequence`, not 0, unless it
        itself spent a ticket (not modeled).
        """
        if type(count) is not int or not 1 <= count <= 250:
            raise Reject('invalid ticket count')
        if type(fee) is not int or fee < 0:
            raise Reject('invalid fee')
        acct = self.account(account)
        if sequence != acct.sequence:
            raise Reject('sequence mismatch')
        if len(acct.tickets) + count > 250:
            raise Reject('too many tickets')
        first = acct.sequence + 1
        tickets = acct.tickets | frozenset(range(first, first + count))
        acct = replace(acct, sequence=first + count, tickets=tickets)
        return self._put_account(account, acct).close()

    def submit(self, account, result, *, sequence, fee, body, ticket=None, last_ledger=None):
        if not isinstance(result, ResultClass):
            raise Reject('invalid result')
        if type(sequence) is not int or sequence < 0:
            raise Reject('invalid sequence')
        if type(fee) is not int or fee < 0 or not isinstance(body, bytes) or not body:
            raise Reject('invalid transaction')
        acct = self.account(account)
        if ticket is None:
            if sequence != acct.sequence:
                raise Reject('sequence mismatch')
        else:
            if sequence != 0:
                raise Reject('ticket transaction sequence must be 0')
            if type(ticket) is not int or ticket not in acct.tickets:
                raise Reject('unknown ticket')
        if result is ResultClass.EXPIRED:
            if last_ledger is None or type(last_ledger) is not int or self.index <= last_ledger:
                raise Reject('not expired')
        prior = [
            tx for tx in self.open_tx
            if tx.account == account and tx.sequence == sequence and tx.ticket == ticket
        ]
        if result is ResultClass.REPLACED:
            if prior:
                raise Reject('already replaced')
            held = self.open_tx + (OpenTx(account, sequence, ticket, fee, body),)
            return replace(self, open_tx=held)
        if result in INCLUDED:
            if prior and fee <= max(tx.fee for tx in prior):
                raise Reject('fee bump must raise the fee')
            if prior and any(tx.body == body for tx in prior):
                raise Reject('replacement must differ')
            if ticket is None:
                acct = replace(acct, sequence=acct.sequence + 1)
            else:
                acct = replace(acct, tickets=acct.tickets - {ticket})
            kept = tuple(
                tx for tx in self.open_tx
                if not (tx.account == account and tx.sequence == sequence and tx.ticket == ticket)
            )
            return replace(self._put_account(account, acct), open_tx=kept).close()
        if result in UNINCLUDED:
            return self
        raise Reject('invalid result')


@dataclass(frozen=True)
class CounterRecord:
    """One validator-keys counter file.

    The file is named by the 48-byte key. The same key is also written
    inside the file. A file whose contents name a different key is not
    trusted.
    """

    filename_key: bytes
    public_key: bytes
    structure: tuple
    next_counter: int = 0
    exhausted: bool = False

    def __post_init__(self):
        for key in (self.filename_key, self.public_key):
            if not isinstance(key, bytes) or len(key) != PUBKEY_LEN:
                raise Reject('invalid public key')
        if type(self.next_counter) is not int or self.next_counter < 0:
            raise Reject('invalid counter')


@dataclass(frozen=True)
class ValidatorState:
    """xrplf/alphanet-shrincs-validator-keys ShrincsState.h.

    The next counter is written before a stateful signature is returned.
    The model treats that returned state as the synced file. A missing
    file, a mismatched key or structure, a lock held by someone else, a
    failed write, or a budget of zero yields no counter: the signer uses
    the stateless path. Creating a file that already exists is refused,
    so a counter is not reset by generating the key again.
    """

    records: tuple = ()

    def create(self, public_key, structure):
        structure_budget(structure)
        if any(rec.filename_key == public_key for rec in self.records):
            raise Reject('counter file already exists')
        rec = CounterRecord(public_key, public_key, structure, 0, False)
        return replace(self, records=self.records + (rec,))

    def take(self, public_key, structure, *, locked_by_other=False, write_ok=True):
        """Return (state, counter or None). None means sign stateless."""
        if locked_by_other:
            return self, None
        budget = structure_budget(structure)
        rec = next((item for item in self.records if item.filename_key == public_key), None)
        if rec is None or rec.structure != structure or rec.public_key != public_key:
            return self, None
        if budget == 0 or rec.exhausted or rec.next_counter >= budget:
            return self, None
        if not write_ok:
            return self, None
        # Successor is durable before the counter is handed to the signer.
        last = rec.next_counter + 1 == budget
        updated = replace(
            rec,
            next_counter=rec.next_counter + 1,
            exhausted=last or rec.exhausted,
        )
        records = tuple(
            updated if item.filename_key == public_key else item for item in self.records
        )
        return replace(self, records=records), rec.next_counter


def tx_message(account, sequence, fee, body, ticket=None):
    """Distinct bytes for two attempts. The fee is inside the message."""
    ticket_s = '' if ticket is None else str(ticket)
    return f'{account}|{sequence}|{ticket_s}|{fee}|'.encode() + body


class Tests(unittest.TestCase):
    def test_sizes_and_field_length(self):
        self.assertEqual(signature_size_bounds(Component.STATEFUL), (548, 4619))
        self.assertEqual(signature_size_bounds(Component.STATELESS), (5777, 5777))
        self.assertEqual(STATELESS_BUDGET, 2**40)
        self.assertEqual(UNBALANCED_BUDGETS, (32, 256))
        key = bytes(range(48))
        self.assertEqual(xrpl_key_field_len(key), 49)
        field = xrpl_shrincs_key(key)
        self.assertEqual(field[0], SHRINCS_HEADER)
        self.assertEqual(field[1:], key)
        self.assertEqual(len(field), 49)
        self.assertEqual(structure_budget(XRPL_ACCOUNT_STRUCTURE), 32)
        self.assertEqual(structure_budget(XRPL_VALIDATOR_STRUCTURE), 0)
        for bad in (b'', bytes(33), bytes(49), bytes(47)):
            with self.assertRaises(Reject):
                xrpl_key_field_len(bad)

    def test_rejects_bad_signer(self):
        good = bytes([7]) * 48
        for args in (
            ('k', bytes(33), 32),
            ('k', good, 0),
            ('k', good, -1),
            ('', good, 32),
        ):
            with self.assertRaises(Reject):
                Signer(*args)

    def test_monotonic_and_persist_before_sign(self):
        s = Signer('k', bytes([3]) * 48, 4)
        with self.assertRaisesRegex(Reject, 'persist before sign'):
            s.sign_stateful(b'm')
        prepared = s.persist()
        self.assertEqual((prepared.persisted, prepared.reserved), (1, 0))
        with self.assertRaisesRegex(Reject, 'signature pending'):
            prepared.persist()
        s, sig = prepared.sign_stateful(b'm0')
        self.assertEqual((sig.counter, s.counter, s.reserved), (0, 1, None))
        s, sig = s.sign(b'm1')
        self.assertEqual(sig.counter, 1)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            record_use(s.issued, 0, b'other', replay_ok=False)
        rolled = replace(s, counter=0, persisted=0, reserved=0)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            rolled.sign_stateful(b'other')

    def test_crash_after_persist_skips_counter(self):
        s = Signer('k', bytes([3]) * 48, 4).persist()
        restarted = s.load()
        self.assertEqual((restarted.counter, restarted.reserved), (1, None))
        restarted, sig = restarted.sign(b'after')
        self.assertEqual(sig.counter, 1)
        burned = [c for c, msg in restarted.issued if msg is None]
        self.assertEqual(burned, [0])
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            record_use(restarted.issued, 0, b'late')

    def test_forgotten_persist_is_reuse_of_two_messages(self):
        s = Signer('k', bytes([3]) * 48, 4)
        same, leaked = s.sign_forgetting_persist(b'one')
        self.assertEqual((same.counter, same.persisted), (0, 0))
        _, again = same.sign(b'two')
        self.assertEqual(leaked.counter, again.counter)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([
                (s.key_id, leaked.counter, leaked.message),
                (s.key_id, again.counter, again.message),
            ])
        audit([
            (s.key_id, leaked.counter, leaked.message),
            (s.key_id, leaked.counter, leaked.message),
        ])

    def test_last_slot_records_exhaustion_before_signature(self):
        s = Signer('k', bytes([9]) * 48, 32)
        for i in range(31):
            s, sig = s.sign(b'm%d' % i)
            self.assertEqual(sig.counter, i)
        self.assertEqual((s.counter, s.exhaustion_recorded), (31, False))
        prepared = s.persist()
        self.assertTrue(prepared.exhaustion_recorded)
        self.assertEqual(prepared.reserved, 31)
        s, sig = prepared.sign_stateful(b'last')
        self.assertEqual(sig.counter, 31)
        self.assertEqual(s.public_key, prepared.public_key)
        with self.assertRaisesRegex(Reject, 'stateful'):
            s.sign(b'more', Component.STATEFUL)
        s, fallback = s.sign(b'fallback')
        self.assertIsNone(fallback.counter)
        self.assertEqual(fallback.component, Component.STATELESS)
        self.assertEqual(fallback.public_key, s.public_key)
        self.assertEqual(s.counter, 32)

    def test_unbalanced_budgets_switch_under_the_same_key(self):
        for budget in UNBALANCED_BUDGETS:
            with self.subTest(budget=budget):
                key = bytes([budget % 251]) * 48
                s = Signer('k', key, budget)
                for i in range(budget):
                    s, sig = s.sign(b'b%d' % i)
                    self.assertEqual(sig.component, Component.STATEFUL)
                self.assertEqual(len([m for _, m in s.issued if m is not None]), budget)
                s, sig = s.sign(b'stateless')
                self.assertEqual(sig.component, Component.STATELESS)
                self.assertEqual(sig.public_key, key)
                self.assertEqual(xrpl_key_field_len(sig.public_key), 49)
                self.assertEqual(s.counter, budget)

    def test_uncertain_uses_stateless_path_and_may_rotate(self):
        s, sig = Signer('k', bytes([4]) * 48, 32).sign(b'before')
        lost = s.mark_uncertain()
        with self.assertRaisesRegex(Reject, 'stateful'):
            lost.sign(b'no', Component.STATEFUL)
        lost, sig = lost.sign(b'still')
        self.assertEqual(sig.component, Component.STATELESS)
        self.assertEqual(sig.public_key, s.public_key)
        self.assertTrue(verifier_accepts(sig, b'still', s.public_key))
        old, new = lost.retire_for('k2', bytes([5]) * 48, 32)
        with self.assertRaisesRegex(Reject, 'signing refused'):
            old.sign(b'old')
        new, sig = new.sign(b'fresh')
        self.assertEqual(sig.counter, 0)
        self.assertNotEqual(new.public_key, old.public_key)

    def test_compromise_refuses_both_paths_until_rotation(self):
        s, prior = Signer('k', bytes([4]) * 48, 32).sign(b'before')
        bad = s.mark_compromised()
        for component in (Component.STATEFUL, Component.STATELESS, None):
            with self.assertRaisesRegex(Reject, 'refused'):
                bad.sign(b'x', component)
        self.assertTrue(verifier_accepts(prior, b'before', s.public_key))
        self.assertFalse(verifier_sees_reuse([prior, prior]))
        old, new = bad.retire_for('k2', bytes([8]) * 48, 256)
        with self.assertRaises(Reject):
            old.sign_stateless(b'no')
        new, sig = new.sign(b'yes')
        self.assertEqual((sig.counter, new.budget), (0, 256))
        self.assertNotEqual(sig.public_key, old.public_key)

    def test_naive_rollback_reuses_a_counter(self):
        s = Signer('k', bytes([4]) * 48, 32)
        issued = []
        for i in range(3):
            s, sig = s.sign(b'm%d' % i)
            issued.append(sig)
        rolled = s.naive_rollback()
        self.assertEqual(rolled.counter, 0)
        _, again = rolled.sign(b'different')
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([(sig.key_id, sig.counter, sig.message) for sig in issued] + [
                (again.key_id, again.counter, again.message),
            ])
        seed = s.mark_uncertain()
        with self.assertRaises(Reject):
            seed.sign(b'stateful', Component.STATEFUL)

    def test_second_device_is_refused_and_a_split_reuses(self):
        s = Signer('k', bytes([4]) * 48, 32)
        locked = s.open_on('phone')
        with self.assertRaisesRegex(Reject, 'concurrent'):
            locked.open_on('laptop')
        locked.open_on('phone')
        left, a = s.sign(b'from-phone')
        right, b = s.sign(b'from-laptop')
        self.assertEqual(a.counter, b.counter)
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([
                (a.key_id, a.counter, a.message),
                (b.key_id, b.counter, b.message),
            ])
        self.assertEqual(left.counter, 1)
        self.assertEqual(right.counter, 1)

    def test_verifier_accepts_both_components_without_seeing_reuse(self):
        key = bytes([6]) * 48
        base = Signer('k', key, 4)
        _, a = base.sign_forgetting_persist(b'one')
        _, b = base.sign_forgetting_persist(b'two')
        _, stateless = base.sign(b'stateless', Component.STATELESS)
        self.assertTrue(verifier_accepts(a, b'one', key))
        self.assertTrue(verifier_accepts(b, b'two', key))
        self.assertTrue(verifier_accepts(stateless, b'stateless', key))
        self.assertIsNone(stateless.counter)
        self.assertFalse(verifier_sees_reuse([a, b, stateless]))
        with self.assertRaisesRegex(Reject, 'counter reuse'):
            audit([(a.key_id, a.counter, a.message), (b.key_id, b.counter, b.message)])
        self.assertFalse(verifier_accepts(a, b'other', key))
        self.assertFalse(verifier_accepts(a, b'one', bytes([9]) * 48))

    def test_ledger_has_no_counter_and_ticket_numbering(self):
        self.assertNotIn('counter', Ledger.__dataclass_fields__)
        led = Ledger(10, (('a', Acct(sequence=10)),))
        led = led.create_tickets('a', 2, sequence=10, fee=10)
        acct = led.account('a')
        self.assertEqual(acct.sequence, 13)
        self.assertEqual(acct.tickets, frozenset((11, 12)))
        self.assertEqual(led.index, 11)

    def test_included_results_consume_sequence_and_others_do_not(self):
        start = Ledger(1, (('a', Acct(sequence=5)),))
        for result in (ResultClass.TES, ResultClass.TEC):
            with self.subTest(result=result):
                led = start.submit('a', result, sequence=5, fee=10, body=b'ok')
                self.assertEqual(led.account('a').sequence, 6)
                with self.assertRaisesRegex(Reject, 'sequence mismatch'):
                    led.submit('a', ResultClass.TES, sequence=5, fee=10, body=b'again')
        for result in (ResultClass.TEM, ResultClass.TEF, ResultClass.TER):
            with self.subTest(result=result):
                led = start.submit('a', result, sequence=5, fee=10, body=b'bad')
                self.assertEqual(led.account('a').sequence, 5)
                led = led.submit('a', ResultClass.TES, sequence=5, fee=10, body=b'retry')
                self.assertEqual(led.account('a').sequence, 6)


if __name__ == '__main__':
    unittest.main(verbosity=2)
