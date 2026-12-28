"""Pure-Python metrics, matching, conservation, CI & parity helpers for Issue #28.

Shared between Workload A (frozen uart_spi_i2c.trw), Workload B (busy 7-clk reaction),
local unit/negative-control tests, and future Issue #29 before/after comparisons.
"""
from __future__ import annotations

import math
from typing import Any

# Default 10 deterministic phase offsets (clocks) covering:
#   - 0 (exact triple-simultaneous start alignment)
#   - 9 distinct residues mod 20 and all 4 residues mod 4
DEFAULT_OFFSETS_CLK = [0, 37, 82, 131, 174, 219, 265, 316, 368, 413]

# Default SPI half-periods at 50 MHz (1 byte = 16 * half clocks):
#   half=60 -> 416.7 kHz (960 clks/B, lower clean bracket)
#   half=45 -> 555.6 kHz (720 clks/B, documented ceiling)
#   half=40 -> 625.0 kHz (640 clks/B, knee)
#   half=32 -> 781.3 kHz (512 clks/B, guaranteed overload < 524 clks/poll)
DEFAULT_RATES = [
    ("417k", 60),
    ("556k", 45),
    ("625k", 40),
    ("781k", 32),
]

HOST_POLL_CLKS = 524   # chiplib.Pins.poll() at H=4 (SCK = clk/8)
HOST_WRITE_CLKS = 396  # chiplib.Pins.write() at H=4 (SCK = clk/8)
Z_95 = 1.959963984540054


def non_repeating_byte(idx: int, salt: int = 17) -> int:
    """Deterministic bijective sequence mod 256 (gcd(131, 256) == 1)."""
    return (idx * 131 + salt) & 0xFF


def wilson_95_two_sided(successes: int, n: int) -> dict[str, Any]:
    """Two-sided 95% Wilson score interval for k successes in n Bernoulli trials.

    Note: assumes i.i.d. sampling; for deterministic periodic phase sweeps, report
    alongside exact k/n and flag as an i.i.d. reference bound (not a phase proof).
    """
    if n <= 0 or successes < 0 or successes > n:
        raise ValueError(f"invalid binomial counts: successes={successes}, n={n}")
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
        "convention": "two_sided_95_wilson_iid_reference",
    }


def _nearest_rank(sorted_vals: list[int | float], pct: float) -> float:
    idx = math.ceil((pct / 100.0) * len(sorted_vals)) - 1
    idx = max(0, min(len(sorted_vals) - 1, idx))
    return float(sorted_vals[idx])


def percentiles(samples: list[int | float]) -> dict[str, Any]:
    """Exact nearest-rank distribution summary (no bucket smoothing)."""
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


def ipdv_adjacent_offered(offered_idx_to_latency: dict[int, int | float]) -> dict[str, Any]:
    """RFC 3393 consecutive-event IPDV strictly over adjacent *offered* indices.

    Pairs (i, i+1) where either event was lost are excluded so drops never masquerade
    as jitter spikes. Always pair the returned summary with the loss count.
    """
    diffs = []
    abs_diffs = []
    for idx in sorted(offered_idx_to_latency):
        if (idx + 1) in offered_idx_to_latency:
            d = offered_idx_to_latency[idx + 1] - offered_idx_to_latency[idx]
            diffs.append(d)
            abs_diffs.append(abs(d))
    return {
        "pairs": len(diffs),
        "signed": percentiles(diffs),
        "abs": percentiles(abs_diffs),
    }


def match_forward_scan(
    offered: list[int],
    received: list[int],
    offered_ts: list[int] | None = None,
    rx_ts: list[int] | None = None,
    *,
    max_lookahead: int = 128,
) -> dict[str, Any]:
    """Forward-scan-only causal subsequence matcher (catches silent overwrite vs drop-new).

    Reports `ambiguous_match_count` whenever a received byte matches more than one
    candidate within the lookahead window (flagging potential 8-bit value aliasing).
    """
    if offered_ts is not None and len(offered_ts) != len(offered):
        raise ValueError("offered_ts length mismatch")
    if rx_ts is not None and len(rx_ts) != len(received):
        raise ValueError("rx_ts length mismatch")

    i = 0
    matched: list[tuple[int, int]] = []  # (offered_idx, rx_idx)
    dropped: list[int] = []
    unmatched_rx: list[int] = []
    ambiguous = 0

    for j, rval in enumerate(received):
        limit = min(len(offered), i + max_lookahead)
        hits = []
        for k in range(i, limit):
            if offered[k] != rval:
                continue
            if offered_ts is not None and rx_ts is not None and rx_ts[j] < offered_ts[k]:
                continue
            hits.append(k)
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
        "unmatched_rx_indices": unmatched_rx,
        "unmatched_rx_count": len(unmatched_rx),
        "in_order_ok": len(unmatched_rx) == 0,
        "ambiguous_match_count": ambiguous,
        "latencies_by_offered_idx": latencies,
    }


def conservation_check(
    offered: int, rx: int, overrun_dropped: int, in_flight_at_cutoff: int = 0
) -> dict[str, Any]:
    """Verify exact per-protocol token conservation."""
    accounted = rx + overrun_dropped + in_flight_at_cutoff
    delta = offered - accounted
    return {
        "offered": offered,
        "rx": rx,
        "overrun_dropped": overrun_dropped,
        "in_flight_at_cutoff": in_flight_at_cutoff,
        "delta": delta,
        "ok": (delta == 0) and rx >= 0 and overrun_dropped >= 0 and in_flight_at_cutoff >= 0,
    }


def utilization_budget(
    spi_half: int,
    uart_cpb: float = 50_000_000 / 115_200,
    i2c_cpb: float = 500.0,
    *,
    include_uart_tx_write: bool = True,
    include_i2c_ev_write: bool = False,
) -> dict[str, Any]:
    """First-principles shared-host utilization estimate at 50 MHz (zero empty polls)."""
    spi_clks_per_b = 16 * spi_half
    uart_clks_per_b = 10 * uart_cpb
    i2c_clks_per_b = 9 * i2c_cpb
    u_spi_rx = HOST_POLL_CLKS / spi_clks_per_b
    u_uart_rx = HOST_POLL_CLKS / uart_clks_per_b
    u_i2c_rx = HOST_POLL_CLKS / i2c_clks_per_b
    rx_only = u_spi_rx + u_uart_rx + u_i2c_rx
    u_uart_tx_wr = (HOST_WRITE_CLKS / uart_clks_per_b) if include_uart_tx_write else 0.0
    u_i2c_ev_wr = (HOST_WRITE_CLKS / i2c_clks_per_b) if include_i2c_ev_write else 0.0
    total = rx_only + u_uart_tx_wr + u_i2c_ev_wr
    return {
        "spi_clks_per_b": spi_clks_per_b,
        "spi_hz": round(50_000_000 / (2 * spi_half), 1),
        "u_spi_rx": round(u_spi_rx, 4),
        "u_uart_rx": round(u_uart_rx, 4),
        "u_i2c_rx": round(u_i2c_rx, 4),
        "u_rx_only_sum": round(rx_only, 4),
        "u_uart_tx_write": round(u_uart_tx_wr, 4),
        "u_i2c_ev_write": round(u_i2c_ev_wr, 4),
        "u_total_optimistic": round(total, 4),
        "exceeds_100pct_rx_only": rx_only > 1.0,
        "exceeds_100pct_with_writes": total > 1.0,
    }


def diff_parity(ref_runs: dict[str, Any], cand_runs: dict[str, Any]) -> dict[str, Any]:
    """Strict ±0-clock differential parity check across shared (rate, offset) run keys."""
    shared = sorted(set(ref_runs) & set(cand_runs))
    mismatches: list[dict[str, Any]] = []
    for k in shared:
        a, b = ref_runs[k], cand_runs[k]
        for field in (
            "spi_offered", "spi_rx", "spi_dropped", "spi_tail_unmatched",
            "uart_rx", "uart_dropped", "i2c_rx", "i2c_dropped",
            "unit_flags", "dropped_regs",
            "spi_lat_min", "spi_lat_p50", "spi_lat_p99", "spi_lat_max",
        ):
            va = a.get(field)
            vb = b.get(field)
            if va != vb:
                mismatches.append({"run": k, "field": field, "verilator": va, "icarus": vb})
    return {
        "shared_runs": len(shared),
        "mismatches": mismatches,
        "parity_ok": len(shared) > 0 and len(mismatches) == 0,
    }
