"""Offline structural checks for sampled XRPL migration evidence.

This is not an XRPL ledger parser, signature verifier or consensus simulator.
The source labels and observed quorum are metadata, not a trust decision.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

HEX256 = re.compile(r"[0-9A-Fa-f]{64}")
HASH_FIELDS = ("ledger_hash", "parent_hash", "account_hash", "transaction_hash")


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"non-JSON numeric constant: {value}")


def parse(raw):
    return json.loads(raw, object_pairs_hook=strict_object, parse_constant=reject_constant)


def index(value):
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,9}", value):
        value = int(value)
    if type(value) is int and 1 <= value <= 0xFFFFFFFF:
        return value
    raise ValueError("invalid UInt32 ledger index")


def hash256(value):
    if not isinstance(value, str) or HEX256.fullmatch(value) is None:
        raise ValueError("invalid 256-bit hex field")
    return value.upper()


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("missing close time")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("close time requires UTC offset")
    return dt


def read_ledgers(data):
    if not isinstance(data, dict) or not isinstance(data.get("ledgers"), dict):
        raise ValueError("missing ledger map")
    rows = {}
    for key, value in data["ledgers"].items():
        n = index(key)
        if not isinstance(value, dict) or index(value.get("ledger_index")) != n:
            raise ValueError(f"ledger index mismatch at {key}")
        if n in rows:
            raise ValueError("duplicate normalized index")
        rows[n] = {field: hash256(value.get(field)) for field in HASH_FIELDS}
        rows[n]["time"] = timestamp(value.get("close_time_iso"))
    if not rows:
        raise ValueError("empty sample")
    return rows


def inspect(data):
    rows = read_ledgers(data)
    ids = sorted(rows)
    checked = []
    gaps = []
    for a, b in zip(ids, ids[1:]):
        if rows[b]["time"] < rows[a]["time"]:
            raise ValueError(f"reported close times decrease at {a}, {b}")
        if b == a + 1:
            if rows[b]["parent_hash"] != rows[a]["ledger_hash"]:
                raise ValueError(f"adjacent parent mismatch at {b}")
            checked.append([a, b])
        else:
            gaps.append({"after": a, "before": b, "unsampled": b - a - 1})
    if len({row["ledger_hash"] for row in rows.values()}) != len(rows):
        raise ValueError("repeated ledger hash at different indices")
    metadata = data.get("server_info", {})
    if not isinstance(metadata, dict):
        raise ValueError("server_info must be an object")
    quorum = metadata.get("validation_quorum")
    if quorum is not None and (type(quorum) is not int or quorum < 0):
        raise ValueError("invalid reported quorum")
    return {
        "sample_count": len(ids),
        "first_index": ids[0],
        "last_index": ids[-1],
        "adjacent_links_checked": len(checked),
        "unsampled_ledgers": sum(g["unsampled"] for g in gaps),
        "gaps": gaps,
        "reported_quorum": quorum,
        "scope": "structural_sample_only",
        "ledger_hashes_recomputed": False,
        "validator_signatures_verified": False,
        "consensus_safety_or_liveness_proven": False,
    }


def compare(first, second):
    # Matching samples are corroboration of reported fields only.
    inspect(first)
    inspect(second)
    a, b = read_ledgers(first), read_ledgers(second)
    common = sorted(a.keys() & b.keys())
    conflicts = []
    for n in common:
        fields = [k for k in HASH_FIELDS if a[n][k] != b[n][k]]
        if a[n]["time"] != b[n]["time"]:
            fields.append("close_time_iso")
        if fields:
            conflicts.append({"index": n, "fields": fields})
    return {
        "common_indices": common,
        "conflicts": conflicts,
        "matching_records": len(common) - len(conflicts),
        "comparison_status": ("conflict" if conflicts else
                              "matching_overlap" if common else "no_overlap"),
        "independent_provenance_verified": False,
    }


def load(path):
    raw = path.read_bytes()
    return parse(raw), hashlib.sha256(raw).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("--compare", type=Path)
    args = cli.parse_args()
    try:
        data, digest = load(args.snapshot)
        report = inspect(data)
        report["input_sha256"] = digest
        if args.compare:
            other, other_digest = load(args.compare)
            report["comparison"] = compare(data, other)
            report["comparison"]["input_sha256"] = other_digest
        print(json.dumps(report, indent=2))
        if report.get("comparison", {}).get("conflicts"):
            return 1
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        cli.exit(1, f"invalid evidence: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
