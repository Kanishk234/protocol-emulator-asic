"""Independent type/state preflight on v1 raw observations; the oracle is unchanged."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fabric_workload import CASES, CLOCKS, PORTS, WORDS, grade as grade_v1
from run import GOLDEN


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _mapping(value, keys, context):
    _require(type(value) is dict and set(value) == set(keys), f"{context}: wrong object fields")


def _word(value, context):
    _require(value is None or (type(value) is int and value in WORDS),
             f"{context}: not a workload word or null")


def _snapshot(s, mode, context):
    _mapping(s, ("free", "head", "drops"), context)
    _mapping(s["head"], PORTS, context)
    _mapping(s["drops"], PORTS, context)
    _require(type(s["free"]) is bool, f"{context}: free must be boolean")
    for name in PORTS:
        _word(s["head"][name], context)
        d = s["drops"][name]
        _require(type(d) is int and 0 <= d <= 255, f"{context}: invalid 8-bit counter")
    # All tags accepted. For this two-port topology no unread blocking head
    # means free, including after a take (but not on the take's own edge).
    free = s["head"]["fast"] is None and (mode == "tap" or s["head"]["late"] is None)
    _require(s["free"] is free, f"{context}: free disagrees with blocking heads")


def grade(cases):
    _require(hashlib.sha256((ROOT/"oracle.json").read_bytes()).hexdigest() == GOLDEN,
             "event ledger content changed")
    _mapping(cases, CASES, "cases")
    for case, (mode, _) in CASES.items():
        seq = cases[case]
        _require(type(seq) is list and len(seq) == CLOCKS, f"{case}: wrong cycle count")
        for i, row in enumerate(seq):
            ctx = f"{case}:{i}"
            _mapping(row, ("cycle", "pre", "post", "request", "take", "accepted"), ctx)
            _require(type(row["cycle"]) is int and row["cycle"] == i, f"{ctx}: invalid cycle")
            _require(type(row["accepted"]) is bool, f"{ctx}: accepted must be boolean")
            _mapping(row["take"], PORTS, ctx)
            _require(all(type(flag) is bool for flag in row["take"].values()),
                     f"{ctx}: take must be boolean")
            _word(row["request"], ctx)
            for key in ("pre", "post"):
                _snapshot(row[key], mode, f"{ctx}:{key}")
        _require(not any(seq[0]["pre"]["drops"].values()), f"{case}: nonzero initial drops")
    # Contiguity, reset/drain, legal per-edge deltas, payload replacement,
    # observed event ordering and counts come from the original v1 grader.
    return grade_v1(cases)


def load(path):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            _require(k not in result, f"duplicate key: {k}")
            result[k] = v
        return result
    return json.loads(Path(path).read_text(), object_pairs_hook=unique)
