"""Pure-Python metrics, matching, conservation, CI & parity helpers for Issue #29.

Constants verified against chiplib.Pins.xfer() at H=4 (SCK = clk/8) on real RTL:
  - HOST_POLL_CLKS = 529       (8-byte HOST_STATUS+HOST_OUT read)
  - HOST_TIGHT_POLL_CLKS = 522 (8-byte HOST_STATUS+HOST_OUT with t_hold=1, t_high=4)
  - HOST_DIRECT_CLKS = 401     (6-byte direct HOST_OUT read, IRQ-gated)
  - HOST_WRITE_CLKS = 337      (5-byte single-word write)
"""
from __future__ import annotations

import math
from typing import Any

DEFAULT_OFFSETS_CLK = [0, 37, 82, 131, 174, 219, 265, 316, 368, 413]
HOST_POLL_CLKS = 529
HOST_TIGHT_POLL_CLKS = 522
HOST_DIRECT_CLKS = 401
HOST_WRITE_CLKS = 337
Z_95 = 1.959963984540054


def non_repeating_byte(idx: int, salt: int = 17) -> int:
    return (idx * 131 + salt) & 0xFF


def wilson_95_two_sided(successes: int, n: int) -> dict[str, Any]:
    if n <= 0 or successes < 0 or successes > n:
        raise ValueError(f"invalid counts: {successes}/{n}")
    p = successes / n
    z2 = Z_95 * Z_95
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (Z_95 * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    lo = max(0.0, center - half)
    hi = min(1.0, center + half)
    return {
        "k": successes,
        "n": n,
        "point": round(p, 6),
        "ci95_two_sided_low": round(lo, 6),
        "ci95_two_sided_high": round(hi, 6),
        "fail_upper_95": round(1.0 - lo, 6),
    }


def _nearest_rank(sorted_vals: list[int | float], pct: float) -> float:
    idx = math.ceil((pct / 100.0) * len(sorted_vals)) - 1
    idx = max(0, min(len(sorted_vals) - 1, idx))
    return float(sorted_vals[idx])


def percentiles(samples: list[int | float]) -> dict[str, Any]:
    if not samples:
        return {"n": 0, "min": None, "p50": None, "p95": None, "p99": None, "max": None, "mean": None}
    s = sorted(samples)
    return {
        "n": len(s),
        "min": float(s[0]),
        "p50": _nearest_rank(s, 50.0),
        "p95": _nearest_rank(s, 95.0),
        "p99": _nearest_rank(s, 99.0),
        "max": float(s[-1]),
        "mean": round(sum(s) / len(s), 3),
    }


def match_forward_scan(
    offered: list[int],
    received: list[int],
    offered_ts: list[int] | None = None,
    rx_ts: list[int] | None = None,
    *,
    max_lookahead: int = 128,
) -> dict[str, Any]:
    i = 0
    matched: list[tuple[int, int]] = []
    dropped: list[int] = []
    unmatched_rx: list[int] = []
    ambiguous = 0
    for j, rval in enumerate(received):
        limit = min(len(offered), i + max_lookahead)
        hits = [
            k for k in range(i, limit)
            if offered[k] == rval and (offered_ts is None or rx_ts is None or rx_ts[j] >= offered_ts[k])
        ]
        if not hits:
            unmatched_rx.append(j)
            continue
        if len(hits) > 1:
            ambiguous += 1
        pick = hits[0]
        dropped.extend(range(i, pick))
        matched.append((pick, j))
        i = pick + 1
    tail_unmatched = list(range(i, len(offered)))
    latencies: dict[int, int] = {}
    if offered_ts is not None and rx_ts is not None:
        for oi, rj in matched:
            latencies[oi] = rx_ts[rj] - offered_ts[oi]
    return {
        "offered": len(offered),
        "received": len(received),
        "matched": len(matched),
        "dropped_indices": dropped,
        "dropped_count": len(dropped),
        "tail_unmatched_count": len(tail_unmatched),
        "unmatched_rx_count": len(unmatched_rx),
        "in_order_ok": len(unmatched_rx) == 0,
        "ambiguous_match_count": ambiguous,
        "latencies_by_offered_idx": latencies,
    }


def conservation_check(offered: int, rx: int, dropped: int, tail: int = 0) -> dict[str, Any]:
    delta = offered - (rx + dropped + tail)
    return {
        "offered": offered,
        "rx": rx,
        "overrun_dropped": dropped,
        "in_flight_at_cutoff": tail,
        "delta": delta,
        "ok": delta == 0 and rx >= 0 and dropped >= 0 and tail >= 0,
    }


def diff_parity(ref_runs: dict[str, Any], cand_runs: dict[str, Any]) -> dict[str, Any]:
    shared = sorted(set(ref_runs) & set(cand_runs))
    mismatches = []
    for k in shared:
        a, b = ref_runs[k], cand_runs[k]
        for f in (
            "spi_offered", "spi_rx", "spi_dropped", "spi_tail_unmatched",
            "uart_rx", "uart_dropped", "i2c_rx", "i2c_dropped",
            "unit_flags", "dropped_regs",
            "spi_lat_min", "spi_lat_p50", "spi_lat_p99", "spi_lat_max",
        ):
            if a.get(f) != b.get(f):
                mismatches.append({"run": k, "field": f, "verilator": a.get(f), "icarus": b.get(f)})
    return {"shared_runs": len(shared), "mismatches": mismatches, "parity_ok": len(shared) > 0 and not mismatches}
