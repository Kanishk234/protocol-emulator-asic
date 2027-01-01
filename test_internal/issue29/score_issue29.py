"""Aggregate Issue #29 D1-D4/D4_tight, zero-gap model, 8 Mbaud capture & dual-sim parity."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402
from test_zerogap_model import evaluate_all as eval_zerogap  # noqa: E402


def _summarize_load(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    by_rate: dict[str, list[dict]] = {}
    for row in d["runs"]:
        if row.get("odd_tail"):
            continue
        by_rate.setdefault(row["rate"], []).append(row)
    rates = {}
    for rate, rows in sorted(by_rate.items(), key=lambda kv: kv[1][0]["spi_half"], reverse=True):
        zero_loss = sum(
            1 for r in rows
            if all(
                r[p]["rx"] == r[p]["offered"]
                and r[p]["dropped_count"] == 0
                and r[p]["tail_unmatched_count"] == 0
                and r[p]["in_order_ok"] is True
                and r[p]["conservation"]["ok"] is True
                for p in ("spi", "uart", "i2c")
            )
            and r["unit_flags_final"] == [0, 0, 0, 0]
            and all(v == 0 for v in r["dropped_regs_final"])
        )
        rates[rate] = {
            "spi_half": rows[0]["spi_half"],
            "n": len(rows),
            "zero_loss_runs": zero_loss,
            "wilson_fail_upper_95": M.wilson_95_two_sided(zero_loss, len(rows))["fail_upper_95"],
            "spi_drops_range": [min(r["spi"]["dropped_count"] for r in rows), max(r["spi"]["dropped_count"] for r in rows)],
            "uart_drops_range": [min(r["uart"]["dropped_count"] for r in rows), max(r["uart"]["dropped_count"] for r in rows)],
            "i2c_drops_range": [min(r["i2c"]["dropped_count"] for r in rows), max(r["i2c"]["dropped_count"] for r in rows)],
            "spi_p99_worst_clk": max((r["spi"]["latency_all"]["p99"] for r in rows if r["spi"]["latency_all"]["p99"] is not None), default=None),
            "spi_max_clk": max((r["spi"]["latency_all"]["max"] for r in rows if r["spi"]["latency_all"]["max"] is not None), default=None),
            "uart_p99_worst_clk": max((r["uart"]["latency_all"]["p99"] for r in rows if r["uart"]["latency_all"]["p99"] is not None), default=None),
            "i2c_ack_max_clk": max((r["i2c_ack_latency_clk"]["max"] for r in rows if r["i2c_ack_latency_clk"]["max"] is not None), default=None),
            "read_dur_p50_clk": rows[0]["read_dur_clk"]["p50"],
            "conservation_all_ok": all(r[p]["conservation"]["ok"] for r in rows for p in ("spi", "uart", "i2c")),
            "ambiguous_total": sum(r[p]["ambiguous_match_count"] for r in rows for p in ("spi", "uart", "i2c")),
        }
    odd_runs = [r for r in d["runs"] if r.get("odd_tail")]
    odd_tail_ok = bool(odd_runs) and all(
        all(
            r[p]["rx"] == r[p]["offered"]
            and r[p]["dropped_count"] == 0
            and r[p]["tail_unmatched_count"] == 0
            and r[p]["in_order_ok"] is True
            and r[p]["conservation"]["ok"] is True
            for p in ("spi", "uart", "i2c")
        )
        and r["ring_overflow_count"] == 0
        and r["cs_events"] == 2
        and r["unit_flags_final"] == [0, 0, 0, 0]
        and all(v == 0 for v in r["dropped_regs_final"])
        for r in odd_runs
    )
    return {"mode": d["mode"], "source_sha": d["source_sha"], "rates": rates, "odd_tail_runs": len(odd_runs), "odd_tail_ok": odd_tail_ok}


def _compact(r: dict) -> dict:
    return {
        "spi_offered": r["spi"]["offered"], "spi_rx": r["spi"]["rx"],
        "spi_dropped": r["spi"]["dropped_count"], "spi_tail_unmatched": r["spi"]["tail_unmatched_count"],
        "uart_rx": r["uart"]["rx"], "uart_dropped": r["uart"]["dropped_count"],
        "i2c_rx": r["i2c"]["rx"], "i2c_dropped": r["i2c"]["dropped_count"],
        "unit_flags": r["unit_flags_final"], "dropped_regs": r["dropped_regs_final"],
        "spi_lat_min": r["spi"]["latency_all"]["min"], "spi_lat_p50": r["spi"]["latency_all"]["p50"],
        "spi_lat_p99": r["spi"]["latency_all"]["p99"], "spi_lat_max": r["spi"]["latency_all"]["max"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    d = args.dir

    summaries = {}
    for m in ("d1", "d2", "d3", "d4", "d4_tight"):
        p = d / f"{m}_verilator.json"
        if p.exists():
            summaries[m] = _summarize_load(p)

    parity = {}
    for m in ("d4", "d4_tight"):
        pv, pi = d / f"{m}_verilator_parity.json", d / f"{m}_icarus_parity.json"
        if pv.exists() and pi.exists():
            rv = {r["key"]: _compact(r) for r in json.loads(pv.read_text())["runs"]}
            ri = {r["key"]: _compact(r) for r in json.loads(pi.read_text())["runs"]}
            parity[m] = M.diff_parity(rv, ri)

    m8 = {}
    for sim in ("verilator", "icarus"):
        p = d / f"uart8m_{sim}.json"
        if p.exists():
            m8[sim] = json.loads(p.read_text())

    zg = eval_zerogap()
    d4_rates = summaries.get("d4", {}).get("rates", {})
    gate_beat_556 = (
        d4_rates.get("556k", {}).get("n") == 10
        and d4_rates.get("556k", {}).get("zero_loss_runs") == 10
        and any(
            d4_rates.get(rk, {}).get("n") == 10
            and d4_rates.get(rk, {}).get("zero_loss_runs") == 10
            for rk in ("625k", "781k")
        )
    )
    gate_8m = all(
        m8.get(s, {}).get("exact_match") is True
        and m8.get(s, {}).get("offered_bytes") == 1024
        and m8.get(s, {}).get("received_bytes") == 1024
        and m8.get(s, {}).get("u0_flags") == 0
        and m8.get(s, {}).get("l0_framing_errors") == 0
        and m8.get(s, {}).get("l1_ring_overflow") == 0
        and m8.get(s, {}).get("xz_errors_post_reset") == 0
        for s in ("verilator", "icarus")
    )
    gate_parity = all(parity.get(k, {}).get("parity_ok") is True for k in ("d4", "d4_tight"))
    gate_odd_tail = all(
        summaries.get(k, {}).get("odd_tail_runs", 0) >= 1
        and summaries.get(k, {}).get("odd_tail_ok") is True
        for k in ("d4", "d4_tight")
    )

    card = {
        "schema": "tripwire.issue29.scorecard.v1",
        "baseline_ref": "PR #36 @ 7a609486 (417k/556k/625k/781k all 0/10 zero-loss, poll=529 clks)",
        "summaries": summaries,
        "parity": parity,
        "uart_8mbaud": m8,
        "zerogap_model": zg,
        "gates": {
            "beat_556k_10_of_10_zero_loss": gate_beat_556,
            "uart_8mbaud_1024_dual_sim": gate_8m,
            "zerogap_194kbs_direct_packed": any(m["meets_194_kbs"] and m["meets_p99_454_us_at_194_kbs"] for m in zg["models"]),
            "parity_ok_all": gate_parity,
            "odd_tail_ok": gate_odd_tail,
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(card["gates"], indent=2))
    return 0 if all(card["gates"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
