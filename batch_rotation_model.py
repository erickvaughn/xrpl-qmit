"""Offline model of the XRPLF one-key/one-transaction Batch demonstration.

Synthetic key IDs only; no signing, network, wallet derivation, or consensus.
Sequence/fee behavior is a deliberately narrow single-account abstraction.
"""
from dataclasses import dataclass, replace
from enum import Enum


class Reject(ValueError):
    pass


class Result(Enum):
    TES = 'tes'
    TEC = 'tec'
    NON_INCLUDED = 'non-included'  # tem/tef/ter or expiry, not interchangeable in rippled


class Mode(Enum):
    INDEPENDENT = 'tfIndependent'
    ALL_OR_NOTHING = 'tfAllOrNothing'


@dataclass(frozen=True)
class Ledger:
    regular: str
    master_disabled: bool = False
    master: str = 'master'
    sequence: int = 1
    channel_key: str = 'channel-key'
    exposed: frozenset = frozenset()
    retired: frozenset = frozenset()
    fees: int = 0
    payments: int = 0

    def __post_init__(self):
        # An open channel stores its public key on ledger, even before any claim.
        object.__setattr__(self, 'exposed', self.exposed | {self.channel_key})

    def authorize(self, key):
        return key == self.regular or (key == self.master and not self.master_disabled)

    def disable_master(self, signer, *, inner=False):
        # AccountSet asfDisableMaster requires master authentication;
        # XRPLF demonstration reports tecNEED_MASTER_KEY for unsigned inner AccountSet.
        if inner or signer != self.master or self.master_disabled or not self.regular:
            raise Reject('master disable requires standalone master authorization and alternative authority')
        return replace(self, master_disabled=True, exposed=self.exposed | {signer},
                       sequence=self.sequence + 1)

    def publish(self, key):
        # Exposure is not rolled back by a failed or expired transaction.
        return replace(self, exposed=self.exposed | {key})

    def exposed_live_authority(self):
        return frozenset(k for k in self.exposed if self.authorize(k))

    def channel_authorize(self, key):
        # Claim-key scope only; eligibility, expiry, actual signature not modeled.
        return key == self.channel_key


@dataclass(frozen=True)
class Batch:
    signer: str
    next_key: str
    sequence: int
    mode: Mode = Mode.INDEPENDENT
    rotation_first: bool = True
    fee: int = 40


@dataclass(frozen=True)
class Outcome:
    ledger: Ledger
    outer: Result
    rotation: Result | None
    work: Result | None
    rotation_applied: bool
    work_applied: bool


def validate(ledger, batch, *, outer=Result.TES, rotation=Result.TES,
             work=Result.TES):
    """Evaluate a published batch with injected outcome classes.

    For included outer transactions, charge the outer fee and consume its
    sequence even when no inner transaction commits. A non-included inner
    result leaves its sequence unconsumed; the following consecutive inner
    sequence then cannot apply. Actual engine codes and other Batch modes
    require native tests.
    """
    ledger = ledger.publish(batch.signer)
    if not ledger.authorize(batch.signer) or batch.sequence != ledger.sequence:
        outer = Result.NON_INCLUDED
    if outer is Result.NON_INCLUDED:
        return Outcome(ledger, outer, None, None, False, False)
    base = replace(ledger, fees=ledger.fees + batch.fee, sequence=ledger.sequence + 1)
    if outer is Result.TEC:
        return Outcome(base, outer, None, None, False, False)
    if (not batch.next_key or batch.next_key == ledger.regular
            or batch.next_key in ledger.exposed | ledger.retired
            or batch.next_key == ledger.master):
        # Wallet freshness requirement, not a rippled consensus restriction.
        rotation = Result.TEC
    order = [('rotation', rotation), ('work', work)]
    if not batch.rotation_first:
        order.reverse()
    state = base
    results = {}
    applied = set()
    sequence_gap = False
    for op, result in order:
        if sequence_gap:
            result = Result.NON_INCLUDED
        results[op] = result
        if result is Result.NON_INCLUDED:
            sequence_gap = True
            continue
        state = replace(state, sequence=state.sequence + 1)
        if result is Result.TES:
            applied.add(op)
            if op == 'rotation':
                state = replace(state, regular=batch.next_key,
                                retired=state.retired | {state.regular})
            else:
                state = replace(state, payments=state.payments + 1)
    if batch.mode is Mode.ALL_OR_NOTHING and len(applied) != 2:
        state, applied = base, set()
    return Outcome(state, outer, results['rotation'], results['work'],
                   'rotation' in applied, 'work' in applied)


@dataclass(frozen=True)
class Device:
    """Abstract durable inventory and one pending rotation record.

    Independent devices are not synchronized by this object. Production
    wallets need exclusive coordination and durable, rollback-aware storage.
    """
    known: frozenset
    live: str
    pending: Batch | None = None

    def prepare(self, ledger, candidate, *, durable, coordinated):
        if (not ledger.master_disabled or self.live != ledger.regular
                or self.live not in self.known or self.pending is not None
                or self.live in ledger.exposed or not durable or not coordinated
                or candidate in self.known | ledger.exposed | ledger.retired
                or not candidate or candidate == ledger.master):
            raise Reject('unsafe preparation; reconcile or use explicit recovery')
        return replace(self, known=self.known | {candidate},
                       pending=Batch(self.live, candidate, ledger.sequence))

    def reconcile(self, ledger, *, validated, terminal):
        if not validated:
            raise Reject('require validated account state')
        if ledger.regular not in self.known:
            raise Reject('validated live key missing from device backup')
        if self.pending and not terminal:
            # Terminal means validated result or verified expiry/rejection.
            # An RPC submit response alone does not establish finality.
            raise Reject('pending outcome is not terminal')
        return replace(self, live=ledger.regular, pending=None)
