import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from readiness.check_evidence import ROOT, load, validate


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data = load(ROOT / "evidence.json")
        self.criteria = {x["id"] for x in load(ROOT / "criteria.json")["criteria"]}

    def reject(self, fn):
        data = copy.deepcopy(self.data)
        fn(data)
        self.assertTrue(validate(data, self.criteria))

    def test_level_required(self):
        self.reject(lambda d: d["records"][0]["criteria"][0].pop("level"))

    def test_level_closed(self):
        self.reject(lambda d: d["records"][0]["criteria"][0].update(level="complete"))

    def test_duplicate_mapping(self):
        self.reject(lambda d: d["records"][0]["criteria"].append(
            {"id": "AUTH-01", "level": "minimal"}))

    def test_valid(self):
        self.assertEqual(validate(self.data, self.criteria), [])

    def test_no_promotion(self):
        self.reject(lambda d: d["records"][0].update(status="accepted"))

    def test_scope(self):
        self.reject(lambda d: d.update(scope="ready"))

    def test_schema_boolean(self):
        self.reject(lambda d: d.update(schema_version=True))

    def test_failed_run(self):
        self.reject(lambda d: d["records"][0].update(failures=1))

    def test_boolean_count(self):
        self.reject(lambda d: d["records"][0].update(cases=True))

    def test_bad_commit(self):
        self.reject(lambda d: d["records"][0].update(commit="short"))

    def test_bad_pin(self):
        self.reject(lambda d: d["records"][0].update(upstream=None))

    def test_unknown_criterion(self):
        self.reject(lambda d: d["records"][0].update(criteria=[{"id": "NOT-00", "level": "minimal"}]))

    def test_duplicate_pr(self):
        self.reject(lambda d: d["records"].append(copy.deepcopy(d["records"][0])))

    def test_duplicate_job(self):
        self.reject(lambda d: d["records"][1].update(
            run=d["records"][0]["run"], job=d["records"][0]["job"]))

    def test_non_native_counts(self):
        self.reject(lambda d: d["records"][1].update(checks=10))

    def test_added_cases_bound(self):
        self.reject(lambda d: d["records"][0].update(added_cases=56))

    def test_missing_limit(self):
        self.reject(lambda d: d["records"][0].update(limits=""))

    def test_duplicate_json(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.json"
            p.write_text('{"a":1,"a":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load(p)

    def test_nonfinite_json(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.json"
            p.write_text('{"a":NaN}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load(p)


if __name__ == "__main__":
    unittest.main()
