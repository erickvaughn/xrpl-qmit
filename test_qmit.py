"""Candidate policy invariants, not rippled tests. Amounts are integer drops."""
import unittest
from qsoc_state_model import Channel, Reject

C = 100
REG = dict(ledger=C-1, cutoff=C, caller='dest', account_valid=True, claim_valid=True)
PAY = dict(ledger=C, cutoff=C, caller='dest', pq_valid=True)

def illustrative_arithmetic(funded, delivered, genuine):
    """Arithmetic illustration only; does not execute Channel policy paths.
    Genuine is cumulative, not an additional amount. No fees or reopening modeled.
    """
    return {
        'reject_legacy_without_anchor': (0, 0),
        'accept_forged_legacy': (genuine-delivered, funded-genuine),
        'settle_before_cutoff': (genuine-delivered, 0),
        'anchor_then_redeem': (genuine-delivered, 0),
    }

class MigrationInvariants(unittest.TestCase):
    def test_cutoff_boundary(self):
        for ledger in (C-1, C, C+1):
            c = Channel(10,2)
            if ledger < C:
                self.assertEqual(c.register(6, **(REG | {'ledger':ledger})).ceiling,6)
            else:
                with self.assertRaises(Reject): c.register(6, **(REG | {'ledger':ledger}))

    def test_exhaustive_claim_bounds(self):
        cases = 0
        for f in range(1,11):
            for b in range(f):
                for a in range(b+1,f+1):
                    c = Channel(f,b).register(a,**REG)
                    for target in range(f+2):
                        if b < target <= a:
                            n,delta = c.redeem(target,**PAY)
                            self.assertEqual(delta,target-b)
                            self.assertEqual(n.delivered,target)
                            closed,refund = n.close(close_allowed=True)
                            self.assertEqual((closed.closed, b+delta+refund),(True,f))
                        else:
                            with self.assertRaises(Reject): c.redeem(target,**PAY)
                        cases += 1
        self.assertEqual(cases,2145)

    def test_legacy_key_is_not_pq_authority(self):
        c = Channel(10,2).register(6,**REG)
        with self.assertRaises(Reject): c.redeem(6,**(PAY | {'pq_valid':False}))

    def test_expiration_is_not_extended(self):
        c = Channel(10,2).register(6,**REG)
        with self.assertRaises(Reject): c.redeem(6,**(PAY | {'unexpired':False}))
        closed,refund=c.close(close_allowed=True)
        self.assertEqual(refund,8)
        self.assertTrue(closed.closed)
        # A registered but unredeemed claim can lapse under current candidate rules.

    def test_deposit_restriction(self):
        c = Channel(10,2).register(6,**REG)
        for enabled in (False, True):
            with self.subTest(deposit_auth=enabled):
                n, delta = c.redeem(6, **PAY, deposit_auth=enabled)
                self.assertEqual((n.delivered, delta), (6, 4))
                for override in ({'caller': 'attacker'}, {'pq_valid': False}):
                    with self.assertRaises(Reject):
                        c.redeem(6, **(PAY | override), deposit_auth=enabled)
                for preauthorized in (False, True):
                    args = dict(source_authorized=True, deposit_auth=enabled,
                                source_preauthorized=preauthorized)
                    if enabled and not preauthorized:
                        with self.assertRaises(Reject): c.voluntary_payment(6, **args)
                        self.assertEqual((c.delivered, c.ceiling), (2, 6))
                    else:
                        n, delta = c.voluntary_payment(6, **args)
                        self.assertEqual((n.delivered, delta), (6, 4))
        # DepositAuth cannot grant source transaction authority.
        with self.assertRaises(Reject):
            c.voluntary_payment(6, source_authorized=False,
                                deposit_auth=True, source_preauthorized=True)

    def test_source_voluntary_payment_above_ceiling(self):
        c = Channel(10,2).register(6,**REG)
        n,delta=c.voluntary_payment(9,source_authorized=True)
        self.assertEqual((n.delivered,n.ceiling,delta),(9,6,7))
        with self.assertRaises(Reject): n.redeem(6,**PAY)

    def test_early_compromise_limitation(self):
        # A verifier oracle cannot distinguish a forged-but-valid classical claim.
        c=Channel(10,2).register(10,**REG)
        n,delta=c.redeem(10,**PAY)
        self.assertEqual((n.delivered,delta),(10,8))
        # This passing test documents a limitation, not a security guarantee.

    def test_illustrative_arithmetic_only(self):
        self.assertEqual(illustrative_arithmetic(10000,2000,6000),{
            'reject_legacy_without_anchor':(0,0),
            'accept_forged_legacy':(4000,4000),
            'settle_before_cutoff':(4000,0),
            'anchor_then_redeem':(4000,0)})
        # Tuple = genuine entitlement redeemable, additional amount at risk.
        # Arithmetic scenario, not execution of baseline rippled policies.

if __name__=='__main__': unittest.main(verbosity=2)
