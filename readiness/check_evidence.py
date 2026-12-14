"""Structural validation only; no inference of readiness or log authenticity."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCOPE = "Supplement only; all readiness criteria remain open"
FIELDS = {"pr", "kind", "commit", "upstream", "run", "job", "suite",
          "cases", "checks", "failures", "added_cases", "criteria", "scope", "limits"}
PIN = "c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438"


def load(path):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"duplicate JSON key: {key}")
            obj[key] = value
        return obj
    def invalid(value):
        raise ValueError(f"invalid JSON constant: {value}")
    return json.loads(path.read_text(encoding="utf-8"),
                      object_pairs_hook=unique, parse_constant=invalid)


def sha(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{40}", value))


def positive(value):
    return type(value) is int and value > 0


def validate(data, criteria):
    if not isinstance(data, dict) or set(data) != {
            "schema_version", "scope", "register_commit", "records"}:
        return ["invalid supplement fields"]
    if (type(data["schema_version"]) is not int or data["schema_version"] != 1
            or data["scope"] != SCOPE or not sha(data["register_commit"])):
        return ["invalid supplement metadata"]
    rows = data["records"]
    if not isinstance(rows, list) or not rows:
        return ["records must be a nonempty list"]
    errors = []
    seen_prs, seen_jobs = set(), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            errors.append("invalid evidence record fields")
            continue
        pr = row["pr"]
        if not positive(pr) or pr in seen_prs:
            errors.append("invalid or duplicate PR")
            continue
        seen_prs.add(pr)
        kind = row["kind"]
        if kind not in ("native", "model", "tooling"):
            errors.append(f"PR {pr}: invalid evidence type")
        if not sha(row["commit"]) or not all(positive(row[k]) for k in ("run", "job", "cases")):
            errors.append(f"PR {pr}: missing immutable provenance or counts")
        else:
            key = (row["run"], row["job"])
            if key in seen_jobs:
                errors.append(f"PR {pr}: duplicate CI job")
            seen_jobs.add(key)
        if type(row["failures"]) is not int or row["failures"] != 0:
            errors.append(f"PR {pr}: successful evidence requires zero failures")
        if kind == "native":
            if (row["upstream"] != PIN or not positive(row["checks"])
                    or not positive(row["added_cases"])
                    or not positive(row["cases"])
                    or row["added_cases"] > row["cases"]
                    or row["checks"] < row["cases"]):
                errors.append(f"PR {pr}: invalid native pin or counts")
        elif any(row[k] is not None for k in ("upstream", "checks", "added_cases")):
            errors.append(f"PR {pr}: non-native records cannot claim native counts")
        refs = row["criteria"]
        if (not isinstance(refs, list) or not refs
                or any(not isinstance(x, dict) or set(x) != {"id", "level"}
                       or not isinstance(x["id"], str) or x["id"] not in criteria
                       or x["level"] not in ("minimal", "partial") for x in refs)
                or len(refs) != len({x["id"] for x in refs})):
            errors.append(f"PR {pr}: invalid criterion references")
        for k in ("suite", "scope", "limits"):
            if not isinstance(row[k], str) or not row[k].strip():
                errors.append(f"PR {pr}: missing {k}")
    return errors


def main():
    try:
        register = load(ROOT / "criteria.json")
        criteria = {row["id"] for row in register["criteria"]}
        errors = validate(load(ROOT / "evidence.json"), criteria)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"Invalid evidence: {exc}") from exc
    if errors:
        raise SystemExit("\n".join(errors))
    print("Evidence structure valid. All 32 criteria remain open.")


if __name__ == "__main__":
    main()
