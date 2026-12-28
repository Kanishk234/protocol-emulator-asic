"""Aggregate Workload A & B receipts, verify exact ±0-clk parity & evaluate Issue #28 gates."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402


def _compact_for_parity(run: dict) -> dict:
    return {
        "spi_offered": run["spi"]["offered"],
        "spi_rx": run["spi"]["rx"],
        "spi_dropped": run["spi"]["dropped_count"],
        "spi_tail_unmatched": run["spi"]["tail_unmatched_count"],
        "uart_rx": run["uart"]["rx"],
        "uart_dropped": run["uart"]["dropped_count"],
        "i2c_rx": run["i2c"]["rx"],
        "i2c_dropped": run["i2c"]["dropped_count"],
        "unit_flags": run["unit_flags_final"],
        "dropped_regs": run["dropped_regs_final"],
        "spi_lat_min": run["spi"]["latency_all"]["min"],
        "spi_lat_p50": run["spi"]["latency_all"]["p50"],
        "spi_lat_p99": run["spi"]["latency_all"]["p99"],
        "spi_lat_max": run["spi"]["latency_all"]["max"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wla-verilator", type=Path, required=True)
    ap.add_argument("--wla-icarus", type=Path, default=None)
    ap.add_argument("--wla-verilator-parity", type=Path, default=None)
    ap.add_argument("--wlb-verilator", type=Path, required=True)
    ap.add_argument("--wlb-icarus", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    wv = json.loads(args.wla_verilator.read_text(encoding="utf-8"))
    by_rate: dict[str, list[dict]] = {}
    for row in wv["runs"]:
        by_rate.setdefault(row["rate"], []).append(row)

    rate_summary = {}
    for rate, rows in sorted(by_rate.items(), key=lambda kv: kv[1][0]["spi_half"], reverse=True):
        zero_loss = sum(
            1 for r in rows
            if r["spi"]["dropped_count"] == 0
            and r["spi"]["tail_unmatched_count"] == 0
            and r["uart"]["dropped_count"] == 0
            and r["uart"]["tail_unmatched_count"] == 0
            and r["i2c"]["dropped_count"] == 0
            and r["i2c"]["tail_unmatched_count"] == 0
            and r["unit_flags_final"] == [0, 0, 0, 0]
            and all(v == 0 for v in r["dropped_regs_final"])
            and r["spi"]["in_order_ok"]
            and r["uart"]["in_order_ok"]
            and r["i2c"]["in_order_ok"]
        )
        any_loss = sum(
            1 for r in rows
            if r["spi"]["dropped_count"] > 0
            or r["uart"]["dropped_count"] > 0
            or r["i2c"]["dropped_count"] > 0
            or any(r[p]["tail_unmatched_count"] > 0 for p in ("spi", "uart", "i2c"))
            or r["unit_flags_final"] != [0, 0, 0, 0]
            or any(v != 0 for v in r["dropped_regs_final"])
        )
        rate_summary[rate] = {
            "spi_half": rows[0]["spi_half"],
            "spi_hz": rows[0]["utilization"]["spi_hz"],
            "utilization": rows[0]["utilization"],
            "n_offsets": len(rows),
            "zero_loss_runs": zero_loss,
            "loss_runs": any_loss,
            "wilson_95_zero_loss": M.wilson_95_two_sided(zero_loss, len(rows)),
            "spi_p99_worst_clk": max(
                (r["spi"]["latency_all"]["p99"] for r in rows if r["spi"]["latency_all"]["p99"] is not None),
                default=None,
            ),
            "spi_max_clk": max(
                (r["spi"]["latency_all"]["max"] for r in rows if r["spi"]["latency_all"]["max"] is not None),
                default=None,
            ),
            "uart_p99_worst_clk": max(
                (r["uart"]["latency_all"]["p99"] for r in rows if r["uart"]["latency_all"]["p99"] is not None),
                default=None,
            ),
            "i2c_p99_worst_clk": max(
                (r["i2c"]["latency_all"]["p99"] for r in rows if r["i2c"]["latency_all"]["p99"] is not None),
                default=None,
            ),
            "i2c_ack_max_clk": max(
                (r["i2c_ack_latency_clk"]["max"] for r in rows if r["i2c_ack_latency_clk"]["max"] is not None),
                default=None,
            ),
            "conservation_all_ok": all(
                r[p]["conservation"]["ok"] for r in rows for p in ("spi", "uart", "i2c")
            ),
            "ambiguous_total": sum(
                r[p]["ambiguous_match_count"] for r in rows for p in ("spi", "uart", "i2c")
            ),
            "dropped_regs_nonzero_runs": sum(1 for r in rows if any(v != 0 for v in r["dropped_regs_final"])),
        }

    # Exact ±0-clk parity on matched Workload A subset (if both provided)
    wla_parity = {"status": "NOT_RUN"}
    if args.wla_icarus and args.wla_icarus.exists() and args.wla_verilator_parity and args.wla_verilator_parity.exists():
        vi = json.loads(args.wla_icarus.read_text(encoding="utf-8"))
        vv = json.loads(args.wla_verilator_parity.read_text(encoding="utf-8"))
        ref_map = {r["key"]: _compact_for_parity(r) for r in vv["runs"]}
        ic_map = {r["key"]: _compact_for_parity(r) for r in vi["runs"]}
        wla_parity = M.diff_parity(ref_map, ic_map)

    wlb_v = json.loads(args.wlb_verilator.read_text(encoding="utf-8"))
    wlb_parity = {"status": "NOT_RUN"}
    if args.wlb_icarus and args.wlb_icarus.exists():
        wlb_i = json.loads(args.wlb_icarus.read_text(encoding="utf-8"))
        wlb_parity = {
            "parity_ok": (
                wlb_v["full_2lane_histograms"] == wlb_i["full_2lane_histograms"]
                and wlb_v["negctrl_no_urgent_hist"] == wlb_i["negctrl_no_urgent_hist"]
                and wlb_v["negctrl_above1_hist"] == wlb_i["negctrl_above1_hist"]
            ),
            "verilator": wlb_v["full_2lane_histograms"],
            "icarus": wlb_i["full_2lane_histograms"],
        }

    r556 = rate_summary.get("556k", {})
    r781 = rate_summary.get("781k", {})
    gate_781_overload = r781.get("loss_runs", 0) >= 9
    gate_556_clean = r556.get("zero_loss_runs", 0) == 10
    gate_wlb = (
        wlb_v["full_2lane_pass"]
        and wlb_v["negctrl_no_urgent_caught"]
        and wlb_v["negctrl_above1_caught"]
    )
    scorecard = {
        "schema": "tripwire.issue28.scorecard.v1",
        "source_sha": wv.get("source_sha"),
        "rate_summary": rate_summary,
        "wla_parity": wla_parity,
        "wlb_summary": wlb_v,
        "wlb_parity": wlb_parity,
        "gates": {
            "556k_zero_loss_10_of_10": gate_556_clean,
            "781k_overload_detected_ge_9_of_10": gate_781_overload,
            "wlb_7clk_busy_both_lanes_and_negctrls": gate_wlb,
            "wla_dual_sim_parity_exact_0clk": wla_parity.get("parity_ok"),
            "wlb_dual_sim_parity_exact_0clk": wlb_parity.get("parity_ok"),
        },
        "note": (
            "Without host writes, 556k needs 97 % of the host's time and still loses SPI bytes: bytes of all three "
            "protocols that arrive together wait behind each other for HOST_OUT. Issue #29 works on that."
        ),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(scorecard["gates"], indent=2))
    print("RATE SUMMARY:")
    for k, v in rate_summary.items():
        print(f"  {k}: zero_loss={v['zero_loss_runs']}/{v['n_offsets']} loss={v['loss_runs']}/{v['n_offsets']} "
              f"wilson_fail_hi={v['wilson_95_zero_loss']['fail_upper_95']} p99_worst={v['spi_p99_worst_clk']} max={v['spi_max_clk']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
