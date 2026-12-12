"""Illustrative QSOC state model. No cryptography, XRPL network, or production code.
Run: python qsoc_state_model.py. All amounts are integer drops.
Authorization and expiration are abstract inputs, not verified by this model.
"""
from dataclasses import dataclass, replace
import unittest

class Reject(ValueError):
    pass

@dataclass(frozen=True)
class Channel:
    funded: int
    delivered: int
    destination: str = 'dest'
    ceiling: int = 0
    closed: bool = False

    def __post_init__(self):
        if any(type(v) is not int for v in (self.funded, self.delivered, self.ceiling)) or not (0 <= self.delivered <= self.funded and 0 <= self.ceiling <= self.funded):
            raise Reject('invalid state')

    def register(self, amount, *, ledger, cutoff, caller, account_valid, claim_valid, unexpired=True):
        if self.closed or not unexpired or ledger >= cutoff or caller != self.destination or not account_valid or not claim_valid or type(amount) is not int or not max(self.delivered, self.ceiling) < amount <= self.funded:
            raise Reject('registration denied')
        return replace(self, ceiling=amount)

    def redeem(self, balance, *, ledger, cutoff, caller, pq_valid, unexpired=True, deposit_auth=False):
        # Destination-submitted claims satisfy DepositAuth themselves. The flag
        # does not bypass the separate destination/PQ authorization checks.
        if self.closed or not unexpired or ledger < cutoff or caller != self.destination or not pq_valid or type(balance) is not int or not self.delivered < balance <= min(self.funded, self.ceiling):
            raise Reject('redemption denied')
        return replace(self, delivered=balance), balance-self.delivered

    def voluntary_payment(self, balance, *, source_authorized, unexpired=True, deposit_auth=False, source_preauthorized=False):
        # Abstract distinct source/destination accounts and preauthorization.
        # Credential lookup and amendment-specific behavior need native tests.
        if self.closed or not source_authorized or not unexpired or (deposit_auth and not source_preauthorized) or type(balance) is not int or not self.delivered < balance <= self.funded:
            raise Reject('payment denied')
        return replace(self, delivered=balance), balance-self.delivered

    def close(self, *, close_allowed):
        # close_allowed stands for existing XRPL authorization/expiration rules.
        if self.closed or not close_allowed:
            raise Reject('closure denied')
        return replace(self, closed=True), self.funded-self.delivered

class Tests(unittest.TestCase):
    def setUp(self):
        self.c = Channel(10000, 2000)
        self.r = dict(ledger=99,cutoff=100,caller='dest',account_valid=True,claim_valid=True)
        self.d = dict(ledger=100,cutoff=100,caller='dest',pq_valid=True)
        self.a = self.c.register(6000, **self.r)

    def test_register_does_not_transfer(self):
        self.assertEqual((self.a.funded,self.a.delivered,self.a.ceiling),(10000,2000,6000))
    def test_monotonic_registration(self):
        self.assertEqual(self.a.register(7000,**self.r).ceiling,7000)
        for amount in (6000,5000,10001,7000.5):
            with self.assertRaises(Reject): self.a.register(amount,**self.r)
    def test_cutoff_boundary(self):
        for ledger in (100,101):
            with self.assertRaises(Reject): self.a.register(10000,**(self.r|dict(ledger=ledger)))
    def test_invalid_registration(self):
        for override in (dict(caller='attacker'),dict(claim_valid=False),dict(account_valid=False),dict(unexpired=False)):
            with self.assertRaises(Reject): self.c.register(6000,**(self.r|override))
    def test_no_anchor(self):
        with self.assertRaises(Reject): self.c.redeem(6000,**self.d)
    def test_partial_redemption_and_replay(self):
        c,paid=self.a.redeem(4000,**self.d)
        self.assertEqual(paid,2000)
        with self.assertRaises(Reject): c.redeem(4000,**self.d)
        c,paid=c.redeem(6000,**self.d)
        self.assertEqual(paid,2000)
        with self.assertRaises(Reject): c.redeem(6001,**self.d)
    def test_no_escalation(self):
        with self.assertRaises(Reject): self.a.redeem(10000,**self.d)
    def test_redeem_requires_pq_and_fixed_destination(self):
        for override in (dict(pq_valid=False),dict(caller='attacker'),dict(ledger=99),dict(unexpired=False)):
            with self.assertRaises(Reject): self.a.redeem(6000,**(self.d|override))
    def test_voluntary_payment_beyond_anchor(self):
        c,paid=self.a.voluntary_payment(8000,source_authorized=True)
        self.assertEqual((paid,c.ceiling,c.delivered),(6000,6000,8000))
        with self.assertRaises(Reject): c.redeem(6000,**self.d)
    def test_conservation_at_close(self):
        c,paid=self.a.redeem(6000,**self.d)
        c,refund=c.close(close_allowed=True)
        self.assertEqual((paid,refund,c.delivered+refund),(4000,4000,10000))
        with self.assertRaises(Reject): c.redeem(6000,**self.d)
        with self.assertRaises(Reject): c.close(close_allowed=True)
    def test_no_unauthorized_close_or_payment(self):
        with self.assertRaises(Reject): self.a.close(close_allowed=False)
        with self.assertRaises(Reject): self.a.voluntary_payment(8000,source_authorized=False)
    def test_invalid_state(self):
        for args in ((10,11),(10,-1),(-1,0),(10,1.5)):
            with self.assertRaises(Reject): Channel(*args)

if __name__ == '__main__': unittest.main(verbosity=2)
