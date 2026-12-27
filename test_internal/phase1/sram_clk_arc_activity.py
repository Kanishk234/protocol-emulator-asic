"""Diagnostic SRAM A_CLK conditional-arc energy helper (adapted from draft PR #24 @ 07b69da0).

NOT whole-chip or placed workload power. Requires an independently captured,
pre-rising-edge macro-pin CSV ledger covering every clock edge in the half-open window
[start_ns, end_ns), even when A_MEN=0.

Zero edits are made to PR #24; this isolated Phase 1 copy preserves the exact stock
Liberty SHA-256 allowlist and adds explicit delivered-byte denominator support (reporting
N/A whenever delivered_bytes == 0).
"""
from __future__ import annotations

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


def _model(data: bytes) -> tuple[dict[tuple[int, int, int], Decimal], Decimal]:
    digest = hashlib.sha256(data).hexdigest()
    if digest not in STOCK_LIBERTY:
        raise ValueError("Liberty SHA-256 is not an exact qualified stock macro model")
    text = data.decode("utf-8")
    if not re.search(r'internal_power\s+unit\s*:\s*"1e-12\s*\*\s*J/toggle', text):
        raise ValueError("unrecognized internal power energy units")
    if not re.search(r'leakage_power_unit\s*:\s*"1nW"', text):
        raise ValueError("unrecognized leakage units")
    start = re.search(r"\bpin\s*\(A_CLK\)\s*\{", text)
    if start is None:
        raise ValueError("A_CLK pin missing")
    depth = 1
    end = start.end()
    while depth and end < len(text):
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    if depth:
        raise ValueError("unbalanced A_CLK pin block")
    body = text[start.end():end - 1]
    group = re.compile(
        r'internal_power\s*\(\s*\)\s*\{\s*when\s*:\s*"([^"]+)";\s*'
        r'rise_power\("scalar"\)\s*\{\s*values\s*\(([^)]+)\)\s*;\s*\}\s*'
        r'fall_power\("scalar"\)\s*\{\s*values\s*\(([^)]+)\)\s*;\s*\}\s*\}',
        re.S,
    )
    table: dict[tuple[int, int, int], Decimal] = {}
    for cond, rise, fall in group.findall(body):
        parts = [part.strip() for part in cond.split("&")]
        if (
            len(parts) != 3
            or not all(re.fullmatch(r"!?A_(?:MEN|WEN|REN)", part) for part in parts)
            or {part.lstrip("!") for part in parts} != set(PINS)
        ):
            raise ValueError(f"unsupported condition: {cond}")
        state = tuple(int(pin in parts) for pin in PINS)
        if state in table:
            raise ValueError(f"duplicate condition: {cond}")
        rising, falling = Decimal(rise), Decimal(fall)
        if not rising.is_finite() or not falling.is_finite() or rising < 0 or falling != 0:
            raise ValueError("unsupported clock arc (requires nonnegative rise and zero fall)")
        table[state] = rising
    if set(table) != STATES or len(re.findall(r"\binternal_power\s*\(", body)) != 8:
        raise ValueError("incomplete or unexpected clock arc inventory")
    leakage = re.findall(r"(?<![\w])cell_leakage_power\s*:\s*([\d.eE+-]+)\s*;", text)
    if len(leakage) != 1:
        raise ValueError("expected one macro cell leakage value")
    leak = Decimal(leakage[0])
    if not leak.is_finite() or leak < 0:
        raise ValueError("invalid leakage")
    return table, leak


def measure(
    liberty: Path,
    ledger: Path,
    start: int,
    end: int,
    first_edge: int,
    period: int,
    source_sha: str,
    delivered_bytes: int | None = None,
) -> dict:
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("exact lowercase 40-character source commit required")
    if period != 20 or start < 0 or not start < end or not start <= first_edge < min(end, start + period):
        raise ValueError("invalid window/first edge or non-stock 20 ns period")
    if (end - start) % period:
        raise ValueError("window must contain an integer number of cycles")
    if delivered_bytes is not None and delivered_bytes < 0:
        raise ValueError("delivered_bytes cannot be negative")
    liberty_data = Path(liberty).read_bytes()
    liberty_digest = hashlib.sha256(liberty_data).hexdigest()
    table, leak = _model(liberty_data)
    ledger_data = Path(ledger).read_bytes()
    ledger_digest = hashlib.sha256(ledger_data).hexdigest()
    counts = {state: 0 for state in sorted(STATES)}
    expected = iter(range(first_edge, end, period))
    with io.StringIO(ledger_data.decode("utf-8"), newline="") as fh:
        reader = csv.DictReader(fh, strict=True)
        if reader.fieldnames != ["time_ns", *PINS]:
            raise ValueError("ledger must have exact time_ns,A_MEN,A_WEN,A_REN columns")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError("malformed/unexpected ledger columns")
            if not re.fullmatch(r"0|[1-9][0-9]*", row["time_ns"]) or int(row["time_ns"]) != next(expected, None):
                raise ValueError("missing, duplicate, unordered or out-of-window clock edge")
            if any(row[pin] not in ("0", "1") for pin in PINS):
                raise ValueError("unknown or illegal pin activity")
            state = tuple(int(row[pin]) for pin in PINS)
            if state[1] == state[2]:
                raise ValueError("stock wrapper requires WEN and REN complementary")
            counts[state] += 1
    if next(expected, None) is not None:
        raise ValueError("truncated edge ledger")
    energy_pj = sum(table[state] * count for state, count in counts.items())
    # Note: leakage energy over window = leak[nW] * duration[ns] * 1e-6 = pJ
    leak_energy_pj = leak * Decimal(end - start) * Decimal("1e-6")
    if delivered_bytes is None or delivered_bytes == 0:
        arc_epb = "N/A"
    else:
        arc_epb = str((energy_pj + leak_energy_pj) / Decimal(delivered_bytes))
    return {
        "source_sha_claimed_by_caller": source_sha,
        "provenance_base": "adapted from PR #24 @ 07b69da0 scripts/ci/physical_activity.py",
        "liberty_sha256": liberty_digest,
        "edge_ledger_sha256": ledger_digest,
        "window_ns": [start, end],
        "first_edge_ns": first_edge,
        "clock_period_ns": period,
        "clock_edges": sum(counts.values()),
        "joint_state_counts_men_wen_ren": {"".join(map(str, k)): v for k, v in counts.items()},
        "enabled_reads": counts[(1, 0, 1)],
        "enabled_writes": counts[(1, 1, 0)],
        "model_corner": STOCK_LIBERTY[liberty_digest],
        "liberty_estimated_clock_arc_energy_pJ": str(energy_pj),
        "liberty_estimated_clock_arc_mean_power_uW": str(energy_pj * 1000 / Decimal(end - start)),
        "liberty_estimated_leakage_energy_pJ": str(leak_energy_pj),
        "liberty_cell_leakage_nW_not_workload_measured": str(leak),
        "delivered_bytes": delivered_bytes,
        "macro_clk_arc_plus_leak_pJ_per_delivered_byte": arc_epb,
        "measurement_kind": "Liberty-characterized diagnostic estimate; NOT measured workload or silicon power",
        "scope": "macro A_CLK internal-power arcs + cell leakage only; excludes data/control switching, nets, cells, clock tree; DO NOT add to OpenSTA full-chip power (double-counting risk)",
        "whole_chip_power": "computed separately by OpenSTA read_vcd + report_power",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("liberty", type=Path)
    ap.add_argument("ledger", type=Path)
    ap.add_argument("--start-ns", type=int, required=True)
    ap.add_argument("--end-ns", type=int, required=True)
    ap.add_argument("--first-edge-ns", type=int, required=True)
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--delivered-bytes", type=int, default=None)
    args = ap.parse_args()
    print(json.dumps(measure(
        args.liberty, args.ledger, args.start_ns, args.end_ns,
        args.first_edge_ns, 20, args.source_sha, args.delivered_bytes,
    ), indent=2))


if __name__ == "__main__":
    main()
