import unittest
from fractions import Fraction
from storage_cost_model import (
    DAILY, GB, OVScenario, OV_FULL_BYTES, OV_HISTORY_BYTES, OV_LIVE_BYTES,
    break_even_publications_per_day,
)


class StorageCostTests(unittest.TestCase):
    def test_baseline(self):
        self.assertEqual(OVScenario(365, 0, 0).incremental_full_history_storage,
                         365 * DAILY["ov_ip_reference"])

    def test_distinct_publication(self):
        s = OVScenario(1, 1, 1)
        self.assertEqual(s.incremental_full_history_storage, 10_900_000_000 + 140_900)
        self.assertEqual(s.publication_history + s.live_state_at_end, OV_FULL_BYTES)

    def test_retired_key_still_has_historical_cost(self):
        self.assertEqual(OVScenario(1, 100, 0).incremental_full_history_storage,
                         OVScenario(1, 100, 100).incremental_full_history_storage)
        self.assertEqual(OVScenario(1, 100, 0).live_state_at_end, 0)

    def test_preexisting_keys_are_not_charged_again(self):
        s = OVScenario(1, 0, 5, 10)
        self.assertEqual(s.net_live_state_change, -5 * OV_LIVE_BYTES)
        self.assertEqual(s.incremental_full_history_storage, DAILY["ov_ip_reference"])

    def test_rotation_repeated_publication(self):
        s = OVScenario(365, 365, 1, 1)
        self.assertEqual(s.net_live_state_change, 0)
        self.assertEqual(s.incremental_full_history_storage,
                         365 * (DAILY["ov_ip_reference"] + OV_FULL_BYTES))

    def test_no_double_count(self):
        self.assertEqual(OV_HISTORY_BYTES + OV_LIVE_BYTES, OV_FULL_BYTES)

    def test_exact_break_even_and_integer_neighbors(self):
        for scheme in ("ml_dsa_44_inline", "falcon_512_inline"):
            t = break_even_publications_per_day(scheme)
            self.assertEqual(t * OV_FULL_BYTES,
                             DAILY[scheme] - DAILY["ov_ip_reference"])
            floor = t.numerator // t.denominator
            self.assertGreaterEqual(OVScenario(1, floor, floor).savings_vs_inline(scheme), 0)
            self.assertLess(OVScenario(1, floor + 1, 0).savings_vs_inline(scheme), 0)

    def test_annual_savings_at_no_publications(self):
        self.assertEqual(OVScenario(365, 0, 0).savings_vs_inline("ml_dsa_44_inline"),
                         365 * 31_900_000_000)

    def test_invalid_inputs(self):
        for bad in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                OVScenario(1, bad, 0)
        with self.assertRaises(ValueError):
            OVScenario(1, 1, 2)
        with self.assertRaises(ValueError):
            OVScenario(0, 1, 0)
        with self.assertRaises(ValueError):
            break_even_publications_per_day("shrincs")

    def test_zero_duration(self):
        s = OVScenario(0, 0, 4, 4)
        self.assertEqual(s.incremental_full_history_storage, 0)
        self.assertEqual(s.live_state_at_end, 4 * OV_LIVE_BYTES)


if __name__ == "__main__":
    unittest.main()
