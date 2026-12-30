"""Diagnostic SRAM clock-arc energy, NOT whole-chip or placed power.

Input is an independently captured, pre-rising-edge macro-pin ledger. All
clock edges in the half-open window must be present, even with MEN=0.
"""
import argparse
import csv
import hashlib
import io
import itertools
import json
import re
from decimal import Decimal
from pathlib import Path

PINS = ("A_MEN", "A_WEN", "A_REN")
STATES = set(itertools.product((0, 1), repeat=3))
STOCK_LIBERTY = {
    "4cb993f5108050e09de3bd01a5bf0ad433d25380f5dd873e9903f415e1d4c1e2": "fast_1p32V_m55C",
    "44c6ff102ab0a3fc8766b92cbb40a9723bac5aa084a00a111a5a70a772d30a1e": "typ_1p20V_25C",
    "cacb40bf9fd25a5fdde0493415455353c40160e25ef8aa17bcb67b29eee02df5": "slow_1p08V_125C",
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _model(data):
    digest = hashlib.sha256(data).hexdigest()
    if digest not in STOCK_LIBERTY:
        raise ValueError("Liberty SHA-256 is not an exact qualified stock macro model")
    text = data.decode("utf-8")
    if not re.search(r'internal_power\s+unit\s*:\s*"1e-12\s*\*\s*J/toggle', text):
        raise ValueError("unrecognized internal power energy units")
    if not re.search(r'leakage_power_unit\s*:\s*"1nW"', text):
        raise ValueError("unrecognized leakage units")
    start = re.search(r'\bpin\s*\(A_CLK\)\s*\{', text)
    if start is None:
        raise ValueError("A_CLK pin missing")
    depth = 1
    end = start.end()
    while depth and end < len(text):
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    if depth:
        raise ValueError("unbalanced A_CLK pin block")
    body = text[start.end():end-1]
    group = re.compile(r'internal_power\s*\(\s*\)\s*\{\s*when\s*:\s*"([^"]+)";\s*rise_power\("scalar"\)\s*\{\s*values\s*\(([^)]+)\)\s*;\s*\}\s*fall_power\("scalar"\)\s*\{\s*values\s*\(([^)]+)\)\s*;\s*\}\s*\}', re.S)
    table = {}
    for cond, rise, fall in group.findall(body):
        parts = [part.strip() for part in cond.split("&")]
        if len(parts) != 3 or not all(re.fullmatch(r'!?A_(?:MEN|WEN|REN)', part) for part in parts) or {part.lstrip("!") for part in parts} != set(PINS):
            raise ValueError(f"unsupported condition: {cond}")
        state = tuple(int(pin in parts) for pin in PINS)
        if state in table:
            raise ValueError(f"duplicate condition: {cond}")
        rising, falling = Decimal(rise), Decimal(fall)
        if not rising.is_finite() or not falling.is_finite() or rising < 0 or falling != 0:
            raise ValueError("unsupported clock arc (requires nonnegative rise and zero fall)")
        table[state] = rising
    if set(table) != STATES or len(re.findall(r'\binternal_power\s*\(', body)) != 8:
        raise ValueError("incomplete or unexpected clock arc inventory")
    leakage = re.findall(r'(?<![\w])cell_leakage_power\s*:\s*([\d.eE+-]+)\s*;', text)
    if len(leakage) != 1:
        raise ValueError("expected one macro cell leakage value")
    leak = Decimal(leakage[0])
    if not leak.is_finite() or leak < 0:
        raise ValueError("invalid leakage")
    return table, leak


def model(path):
    return _model(Path(path).read_bytes())


def measure(liberty, ledger, start, end, first_edge, period, source_sha):
    if not re.fullmatch(r'[0-9a-f]{40}', source_sha):
        raise ValueError("exact lowercase 40-character source commit required")
    if period != 20 or start < 0 or not start < end or not start <= first_edge < min(end, start + period):
        raise ValueError("invalid window/first edge or non-stock 20 ns period")
    if (end-start) % period:
        raise ValueError("window must contain an integer number of cycles")
    liberty_data = Path(liberty).read_bytes()
    liberty_digest = hashlib.sha256(liberty_data).hexdigest()
    table, leak = _model(liberty_data)
    ledger_data = Path(ledger).read_bytes()
    ledger_digest = hashlib.sha256(ledger_data).hexdigest()
    counts = {state: 0 for state in sorted(STATES)}
    expected = iter(range(first_edge, end, period))
    with io.StringIO(ledger_data.decode("utf-8"), newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != ["time_ns", *PINS]:
            raise ValueError("ledger must have exact time_ns,A_MEN,A_WEN,A_REN columns")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("malformed/unexpected ledger columns")
            if not re.fullmatch(r'0|[1-9][0-9]*', row["time_ns"]) or int(row["time_ns"]) != next(expected, None):
                raise ValueError("missing, duplicate, unordered or out-of-window clock edge")
            if any(row[pin] not in ("0", "1") for pin in PINS):
                raise ValueError("unknown or illegal pin activity")
            state = tuple(int(row[pin]) for pin in PINS)
            if state[1] == state[2]:
                raise ValueError("stock wrapper requires WEN and REN complementary")
            counts[state] += 1
    if next(expected, None) is not None:
        raise ValueError("truncated edge ledger")
    energy = sum(table[state] * count for state, count in counts.items())
    return {
        "source_sha_claimed_by_caller": source_sha,
        "liberty_sha256": liberty_digest, "edge_ledger_sha256": ledger_digest,
        "window_ns": [start, end], "first_edge_ns": first_edge, "clock_period_ns": period,
        "clock_edges": sum(counts.values()),
        "joint_state_counts_men_wen_ren": {"".join(map(str, k)): v for k, v in counts.items()},
        "enabled_reads": counts[(1, 0, 1)], "enabled_writes": counts[(1, 1, 0)],
        "model_corner": STOCK_LIBERTY[liberty_digest],
        "liberty_estimated_clock_arc_energy_pJ": str(energy),
        "liberty_estimated_clock_arc_mean_power_uW": str(energy * 1000 / Decimal(end-start)),
        "measurement_kind": "Liberty-characterized diagnostic estimate; not measured workload or silicon power",
        "liberty_cell_leakage_nW_not_workload_measured": str(leak),
        "scope": "macro A_CLK internal-power arcs only; excludes data/control pin switching, nets, cells, clock tree and all other energy; caller must verify ledger provenance and BIST disabled",
        "whole_chip_power": "not measured", "whole_chip_energy_per_delivered_byte": "not measured",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("liberty", type=Path)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--start-ns", type=int, required=True)
    parser.add_argument("--end-ns", type=int, required=True)
    parser.add_argument("--first-edge-ns", type=int, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    result = measure(args.liberty, args.ledger, args.start_ns, args.end_ns, args.first_edge_ns, 20, args.source_sha)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
