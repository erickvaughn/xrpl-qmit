import unittest
from migration_evidence import compare, inspect, parse


def row(n, h, parent, t):
    return {"ledger_index": str(n), "ledger_hash": h * 64,
            "parent_hash": parent * 64, "account_hash": "A" * 64,
            "transaction_hash": "0" * 64, "close_time_iso": t}


def capture(*rows):
    return {"ledgers": {x["ledger_index"]: x for x in rows},
            "server_info": {"validation_quorum": 5}}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.a = row(10, "1", "0", "2026-12-05T01:00:00Z")
        self.b = row(11, "2", "1", "2026-12-05T01:00:01Z")
        self.c = row(14, "3", "9", "2026-12-05T01:00:02Z")

    def test_adjacent_link(self):
        r = inspect(capture(self.a, self.b))
        self.assertEqual(r["adjacent_links_checked"], 1)
        self.assertEqual(r["unsampled_ledgers"], 0)
        self.assertFalse(r["consensus_safety_or_liveness_proven"])

    def test_sparse_is_not_a_parent_failure(self):
        r = inspect(capture(self.a, self.b, self.c))
        self.assertEqual(r["adjacent_links_checked"], 1)
        self.assertEqual(r["unsampled_ledgers"], 2)

    def test_adjacent_parent_mismatch(self):
        self.b["parent_hash"] = "F" * 64
        with self.assertRaises(ValueError):
            inspect(capture(self.a, self.b))

    def test_conflicting_observations(self):
        other = dict(self.a, account_hash="B" * 64)
        r = compare(capture(self.a), capture(other))
        self.assertEqual(r["conflicts"], [{"index": 10, "fields": ["account_hash"]}])

    def test_matching_observations_not_independence(self):
        r = compare(capture(self.a), capture(self.a))
        self.assertEqual(r["matching_records"], 1)
        self.assertFalse(r["independent_provenance_verified"])

    def test_no_overlap(self):
        r = compare(capture(self.a), capture(self.c))
        self.assertEqual(r["common_indices"], [])
        self.assertEqual(r["comparison_status"], "no_overlap")

    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError):
            parse('{"ledgers": {"10": {}, "10": {}}}')

    def test_invalid_index(self):
        self.a["ledger_index"] = "010"
        with self.assertRaises(ValueError):
            inspect(capture(self.a))

    def test_index_key_mismatch(self):
        with self.assertRaises(ValueError):
            inspect({"ledgers": {"11": self.a}})

    def test_invalid_hash(self):
        self.a["ledger_hash"] = "oops"
        with self.assertRaises(ValueError):
            inspect(capture(self.a))

    def test_reverse_close_time(self):
        self.b["close_time_iso"] = "2026-12-04T23:00:00Z"
        with self.assertRaises(ValueError):
            inspect(capture(self.a, self.b))

    def test_empty_sample(self):
        with self.assertRaises(ValueError):
            inspect(capture())

    def test_reported_quorum_is_metadata(self):
        r = inspect(capture(self.a))
        self.assertEqual(r["reported_quorum"], 5)
        self.assertFalse(r["validator_signatures_verified"])

    def test_non_json_constants(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                parse('{"ignored": ' + token + '}')

    def test_uint32_index_bounds(self):
        for value in ("4294967296", "0", "-1", "999999999999999999999"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                inspect(capture(dict(self.a, ledger_index=value)))
        self.assertEqual(inspect(capture(dict(self.a, ledger_index="4294967295")))["first_index"],
                         4294967295)

    def test_quorum_type(self):
        for value in (True, -1, "5", 5.5):
            data = capture(self.a)
            data["server_info"]["validation_quorum"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                inspect(data)

    def test_metadata_type(self):
        data = capture(self.a)
        data["server_info"] = []
        with self.assertRaises(ValueError):
            inspect(data)

    def test_conflicting_close_time(self):
        r = compare(capture(self.a), capture(dict(self.a, close_time_iso="2026-12-05T01:00:01Z")))
        self.assertEqual(r["conflicts"], [{"index": 10, "fields": ["close_time_iso"]}])
        self.assertEqual(r["comparison_status"], "conflict")

    def test_equivalent_time_offsets(self):
        r = compare(capture(self.a), capture(dict(self.a, close_time_iso="2026-12-04T18:00:00-07:00")))
        self.assertEqual(r["comparison_status"], "matching_overlap")
        self.assertEqual(r["matching_records"], 1)

    def test_public_sparse_excerpt(self):
        # Two publicly recorded UOV drill milestones, not a complete capture.
        # https://pages.xrpl.foundation/quantum-migration/uov-drill-2026-12-05.json
        rows = [
            {"ledger_index": "847641", "ledger_hash": "44D37AAA6C7E032044E9A6B45610A73B967741067FCB8EE589D33D7F7581F43C",
             "parent_hash": "74D63744FBD6DD6A97138197D87B56AA7D373F236ACA9A0C112670128AA6B1FE",
             "transaction_hash": "0" * 64,
             "account_hash": "BD220E7B844A74692E54818E758BBB641D073F1F1068B6B37057B79EE7D3FEA9",
             "close_time_iso": "2026-12-05T06:38:21Z"},
            {"ledger_index": "847677", "ledger_hash": "BB0627780ABF7E0252F796AE3B6BB6DB7C522598DD83E4C4AD673D2F1F4FBFBF",
             "parent_hash": "56406643EA01AEE43618C1DAAE6BDFCFD12F69B3C8CDD32B2F2AF0E64C62E88F",
             "transaction_hash": "0" * 64,
             "account_hash": "C67B9AACA9C0F51D394DEA0FBC61F6683C171B59BACDE114DC8DEAF86FC05C6D",
             "close_time_iso": "2026-12-05T06:40:10Z"},
        ]
        r = inspect(capture(*rows))
        self.assertEqual(r["adjacent_links_checked"], 0)
        self.assertEqual(r["unsampled_ledgers"], 35)


if __name__ == "__main__":
    unittest.main()
