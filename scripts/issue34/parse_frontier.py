"""Extract apples-to-apples Issue #34 60 MHz signoff summary from a finished LibreLane run."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys


def parse_top_paths(rpt_text: str, period_ns: float, limit: int = 25) -> list[dict]:
    blocks = [b for b in re.split(r"(?=^Startpoint: )", rpt_text, flags=re.M) if b.startswith("Startpoint:")]
    rows = []
    for i, b in enumerate(blocks[:limit], 1):
        sp_m = re.search(r"^Startpoint:\s+([^\s]+)", b, re.M)
        ep_m = re.search(r"^Endpoint:\s+([^\s]+)", b, re.M)
        sl_m = re.search(r"([-\d.]+)\s+slack\s+\(", b)
        arr_m = re.search(r"([\d.]+)\s+data arrival time", b)
        req_m = re.search(r"([\d.]+)\s+data required time", b)
        if not (sp_m and ep_m and sl_m and arr_m and req_m):
            continue
        dpart = b.split("data arrival time", 1)[0]
        dly_cnt = 0
        dly_ns = 0.0
        clk_dlybuf_ns = 0.0
        sram_ns = 0.0
        max_slew_ns = 0.0
        for line in dpart.splitlines():
            m = re.match(r"\s*(?:\d+\s+)?([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[\^v]\s+(\S+)", line)
            if not m:
                continue
            slew, delay, pin = float(m.group(2)), float(m.group(3)), m.group(5)
            max_slew_ns = max(max_slew_ns, slew)
            if "hold" in pin and "/X" in pin and "dlygate" in line:
                dly_cnt += 1
                dly_ns += delay
            elif "sram/A_DOUT" in pin:
                sram_ns += delay
            elif "delaybuf_" in pin and "/X" in pin:
                clk_dlybuf_ns += delay
        has_latch = ("g_latch" in dpart) or ("level-sensitive latch" in b.splitlines()[0])
        rows.append({
            "rank": i,
            "startpoint": sp_m.group(1),
            "endpoint": ep_m.group(1),
            "slack_ns": float(sl_m.group(1)),
            "arrival_ns": float(arr_m.group(1)),
            "required_ns": float(req_m.group(1)),
            "sram_ck2q_ns": round(sram_ns, 4),
            "hold_cell_count": dly_cnt,
            "hold_cell_ns": round(dly_ns, 4),
            "clk_delaybuf_ns": round(clk_dlybuf_ns, 4),
            "max_slew_ns": round(max_slew_ns, 4),
            "touches_cfg_latch": has_latch,
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--candidates-file", default="scripts/issue34/candidates.json")
    ap.add_argument("--metrics", required=True, help="runs/wokwi/final/metrics.json")
    ap.add_argument("--sta-dir", required=True, help="Directory containing nom_*_*/functional_setup_frontier.rpt")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    spec = json.loads(pathlib.Path(args.candidates_file).read_text(encoding="utf-8"))
    target = spec["target"]
    metrics = json.loads(pathlib.Path(args.metrics).read_text(encoding="utf-8"))
    sta_dir = pathlib.Path(args.sta_dir)

    period_ns = float(target["target_period_ns"])
    corners = {}
    failures = []
    for c in target["corners"]:
        setup_key = f"timing__setup__ws__corner:{c}"
        hold_key = f"timing__hold__ws__corner:{c}"
        rpt_path = sta_dir / c / "functional_setup_frontier.rpt"
        top_paths = parse_top_paths(rpt_path.read_text(encoding="utf-8", errors="replace"), period_ns) if rpt_path.is_file() else []
        func_ws = top_paths[0]["slack_ns"] if top_paths else None
        raw_setup = metrics.get(setup_key)
        raw_hold = metrics.get(hold_key)
        corners[c] = {
            "raw_setup_ws_ns": raw_setup,
            "raw_hold_ws_ns": raw_hold,
            "functional_setup_ws_ns": func_ws,
            "slew_vio": metrics.get(f"timing__setup_vio__count__corner:{c}"),
            "hold_vio": metrics.get(f"timing__hold_vio__count__corner:{c}"),
            "max_slew_vio": metrics.get(f"design__max_slew_violation__count__corner:{c}"),
            "max_cap_vio": metrics.get(f"design__max_cap_violation__count__corner:{c}"),
            "max_fanout_vio": metrics.get(f"design__max_fanout_violation__count__corner:{c}"),
            "top_5_paths": top_paths[:5],
            "top_25_hold_cells_avg_ns": round(sum(p["hold_cell_ns"] for p in top_paths) / len(top_paths), 4) if top_paths else None,
            "top_25_latch_paths": sum(1 for p in top_paths if p["touches_cfg_latch"]),
            "top_25_sram_paths": sum(1 for p in top_paths if p["sram_ck2q_ns"] > 0),
        }
        if c == "nom_slow_1p08V_125C":
            if func_ws is None or func_ws < target["min_slow_setup_slack_ns"]:
                failures.append(f"slow functional setup {func_ws} < +{target['min_slow_setup_slack_ns']} ns")
            if raw_setup is None or raw_setup < 0:
                failures.append(f"slow raw setup {raw_setup} < 0 ns")
        if c == "nom_fast_1p32V_m40C":
            if raw_hold is None or raw_hold < target["min_fast_hold_slack_ns"]:
                failures.append(f"fast hold {raw_hold} < +{target['min_fast_hold_slack_ns']} ns")
        for vio_key in ("design__max_slew_violation__count__corner:" + c, "design__max_cap_violation__count__corner:" + c, "design__max_fanout_violation__count__corner:" + c):
            v = metrics.get(vio_key)
            if isinstance(v, (int, float)) and v > 0:
                failures.append(f"{vio_key}={v}")

    for k in ("klayout__drc_error__count", "design__lvs_error__count", "antenna__violating__nets"):
        v = metrics.get(k)
        if isinstance(v, (int, float)) and v > 0:
            failures.append(f"{k}={v}")

    summary = {
        "candidate": args.candidate,
        "target_period_ns": period_ns,
        "target_clock_hz": target["target_clock_hz"],
        "clock_uncertainty_ns": target["required_clock_uncertainty_ns"],
        "utilization_pct": metrics.get("design__instance__utilization__stdcell"),
        "core_area_um2": metrics.get("design__core__area"),
        "stdcell_area_um2": metrics.get("design__instance__area__stdcell"),
        "stdcell_count": metrics.get("design__instance__count__stdcell"),
        "drc_errors": metrics.get("klayout__drc_error__count"),
        "lvs_errors": metrics.get("design__lvs_error__count"),
        "antenna_nets": metrics.get("antenna__violating__nets"),
        "corners": corners,
        "failures": failures,
        "passed_issue34_gate": not failures,
    }
    out = pathlib.Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "candidate": args.candidate,
        "passed_issue34_gate": summary["passed_issue34_gate"],
        "slow_func_ws_ns": corners["nom_slow_1p08V_125C"]["functional_setup_ws_ns"],
        "fast_hold_ws_ns": corners["nom_fast_1p32V_m40C"]["raw_hold_ws_ns"],
        "failures": failures,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
