"""Structural tests for readiness evidence reporting, not protocol tests."""
import copy
import json
import unittest

from readiness.check import REGISTER, validate


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(REGISTER.read_text(encoding='utf-8'))

    def test_checked_in_register(self):
        self.assertEqual(validate(self.data), [])

    def test_duplicate_id(self):
        self.data['criteria'].append(copy.deepcopy(self.data['criteria'][0]))
        self.assertTrue(any('duplicate ID' in error for error in validate(self.data)))

    def test_no_criterion_can_disappear(self):
        self.data['criteria'].pop()
        self.assertTrue(validate(self.data))

    def test_model_evidence_cannot_imply_pass(self):
        self.data['criteria'][0]['status'] = 'pass'
        self.assertTrue(any('status exceeds evidence' in e for e in validate(self.data)))

    def test_unverified_row_cannot_claim_test_reference(self):
        row = next(r for r in self.data['criteria'] if r['current_evidence'] == 'none')
        row['references'] = ['test_qmit.py::test_cutoff_boundary']
        self.assertTrue(validate(self.data))

    def test_missing_test_reference(self):
        self.data['criteria'][0]['references'] = ['test_qmit.py::test_not_present']
        self.assertTrue(any('missing referenced test' in e for e in validate(self.data)))

    def test_unpinned_revision(self):
        self.data['baseline']['commit'] = 'main'
        self.assertTrue(validate(self.data))

    def test_unvalidated_promotion_rejected(self):
        self.data['criteria'][0]['current_evidence'] = 'native'
        self.assertTrue(any('extend schema' in e for e in validate(self.data)))

    def test_empty_limitations_rejected(self):
        self.data['criteria'][0]['limitations'] = ''
        self.assertTrue(validate(self.data))

    def test_wrong_domain_rejected(self):
        self.data['criteria'][0]['domain'] = 'Historical ledger integrity'
        self.assertTrue(validate(self.data))


if __name__ == '__main__':
    unittest.main()
