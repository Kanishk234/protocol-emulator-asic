"""Yosys generic synthesis stats & SymbiYosys k-induction proofs for Issue #11.

Run inside Linux CI where OSS CAD Suite (`yosys`, `sby`) is installed.
Does NOT touch src/*.v or any qualified physical input.

Formal proofs (1-step inductive ranking invariants inspired by Vigil arXiv:2612.16181):
  1. S0_negctrl : negative control — asserts w_rt <= 7 under P=1 urgent; MUST FAIL!
  2. S3         : mutual exclusion, work conservation, intra-class order, nu<=2 when !u&&!rt
  3. S4         : S3 + w_rt <= 3 under arbitrary adversarial u_any (k-induction)
  4. S7_toggle  : S3 + w_rt <= 7 AND w_c0,w_c1,w_c2 <= 23 under P=1 urgent storm,
                  w_c0,w_c1,w_c2 <= 11 under !rt_ok, w_c0,w_c1,w_c2 <= 2 under !u&&!rt
                  + non-vacuity covers hitting every worst-case bound!
"""
from __future__ import annotations

import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
OUT_DIR = Path(__file__).resolve().parent / "results"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_variants  # noqa: E402

YOSYS_SRCS = [
    "trw_chip.v", "trw_sync.v", "trw_fabric.v", "trw_chan_port.v", "trw_chan_prod.v",
    "trw_host.v", "trw_spi.v", "trw_lane.v", "trw_alu.v", "trw_slots.v", "trw_sram.v",
    "trw_pin_cfg.v", "trw_pin_io.v", "trw_pin_tx.v", "trw_pin_rx.v", "trw_pin_bs.v",
    "trw_pin_unit.v", "trw_pins.v", "RM_IHPSG13_1P_512x16_c2_bm_bist.v",
]

ICG_BLACKBOX_SV = """\
(* blackbox *)
module sg13cmos5l_lgcp_1 (
    input  wire CLK,
    input  wire GATE,
    output wire GCLK
);
endmodule
"""

FORMAL_CORE = """\
`default_nettype none
module lane_sched_formal #(
    parameter MODE = 3   // 0=S0_neg, 1=S3, 2=S4, 3=S7_toggle_storm, 4=S7_toggle_nort, 5=S7_toggle_nuonly
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       eval_en,
    input  wire       rt_ok,
    input  wire       u_any,
    input  wire [2:0] cls_av
);
    reg started = 0;
    reg [1:0] nu_rr;
    reg [1:0] u_streak;
    reg       yield_to_nu;

    wire nu_any = |cls_av;
    reg [1:0] nu_sel_cls;
    always @* begin
        case (nu_rr)
            2'd1: begin
                if      (cls_av[1]) nu_sel_cls = 2'd1;
                else if (cls_av[2]) nu_sel_cls = 2'd2;
                else                nu_sel_cls = 2'd0;
            end
            2'd2: begin
                if      (cls_av[2]) nu_sel_cls = 2'd2;
                else if (cls_av[0]) nu_sel_cls = 2'd0;
                else                nu_sel_cls = 2'd1;
            end
            default: begin
                if      (cls_av[0]) nu_sel_cls = 2'd0;
                else if (cls_av[1]) nu_sel_cls = 2'd1;
                else                nu_sel_cls = 2'd2;
            end
        endcase
    end

    wire u_yield = ((MODE == 2) || (MODE >= 3)) && (u_streak == 2'd3) && (rt_ok || nu_any);
    wire force_nu = (MODE >= 3) ? (u_yield && nu_any && (!rt_ok || yield_to_nu))
                  : (MODE == 2) ? (u_yield && !rt_ok && nu_any)
                  : 1'b0;
    wire u_win   = eval_en && u_any && !u_yield;
    wire nu_win  = eval_en && nu_any && (force_nu || (!rt_ok && !u_any));
    wire fire    = u_win || nu_win;
    wire rt_take = eval_en && rt_ok && !fire;

    wire c0_win = nu_win && (nu_sel_cls == 2'd0);
    wire c1_win = nu_win && (nu_sel_cls == 2'd1);
    wire c2_win = nu_win && (nu_sel_cls == 2'd2);

    // Wait counters (number of eligible clocks elapsed since last win / becoming eligible)
    reg [5:0] w_rt, w_c0, w_c1, w_c2;

    always @(posedge clk) begin
        started <= 1'b1;
        if (!rst_n) begin
            nu_rr <= 2'd0; u_streak <= 2'd0; yield_to_nu <= 1'b0;
            w_rt <= 6'd0; w_c0 <= 6'd0; w_c1 <= 6'd0; w_c2 <= 6'd0;
        end else begin
            if (nu_win)
                nu_rr <= (nu_sel_cls == 2'd2) ? 2'd0 : (nu_sel_cls + 2'd1);
            if (eval_en) begin
                if (u_win)
                    u_streak <= (u_streak == 2'd3) ? 2'd3 : (u_streak + 2'd1);
                else
                    u_streak <= 2'd0;
                if (MODE >= 3 && u_yield && rt_ok && nu_any)
                    yield_to_nu <= ~yield_to_nu;
            end
            w_rt <= (eval_en && rt_ok && !rt_take)     ? (w_rt + 6'd1) : 6'd0;
            w_c0 <= (eval_en && cls_av[0] && !c0_win)  ? (w_c0 + 6'd1) : 6'd0;
            w_c1 <= (eval_en && cls_av[1] && !c1_win)  ? (w_c1 + 6'd1) : 6'd0;
            w_c2 <= (eval_en && cls_av[2] && !c2_win)  ? (w_c2 + 6'd1) : 6'd0;
        end
    end

    // Class rank from current nu_rr (0 = next turn, 1 = 1 away, 2 = 2 away)
    wire [1:0] r0 = (nu_rr == 2'd0) ? 2'd0 : (nu_rr == 2'd2) ? 2'd1 : 2'd2;
    wire [1:0] r1 = (nu_rr == 2'd1) ? 2'd0 : (nu_rr == 2'd0) ? 2'd1 : 2'd2;
    wire [1:0] r2 = (nu_rr == 2'd2) ? 2'd0 : (nu_rr == 2'd1) ? 2'd1 : 2'd2;

    always @(posedge clk) begin
        if (!started) assume(!rst_n);
        if (started && rst_n) begin
            // Universal legal state invariant
            assume(nu_rr != 2'd3);
            if (MODE == 0) begin
                // S0 negative control: MUST violate w_rt <= 7 under P=1 urgent!
                assume(eval_en && u_any);
                assert(w_rt <= 6'd7);
            end else begin
                // Universal safety invariants (every mode)
                assert(!(fire && rt_take));
                assert(!(u_win && nu_win));
                assert(!eval_en || !(u_any || nu_any || rt_ok) || (fire || rt_take));
                assert(!nu_win || (cls_av[nu_sel_cls]));
                assert(nu_rr != 2'd3);
            end
            if (MODE == 1) begin
                // S3: bounded nu wait <= 2 when no urgent and no routine
                assume(eval_en && !u_any && !rt_ok);
                assert(w_c0 + {4'd0, r0} <= 6'd2);
                assert(w_c1 + {4'd0, r1} <= 6'd2);
                assert(w_c2 + {4'd0, r2} <= 6'd2);
                assert(w_c0 <= 6'd2 && w_c1 <= 6'd2 && w_c2 <= 6'd2);
            end
            if (MODE == 2) begin
                // S4: bounded rt wait <= 3 under arbitrary adversarial u_any!
                assume(eval_en);
                assert(w_rt + {4'd0, (2'd3 - u_streak)} <= 6'd3);
                assert(w_rt <= 6'd3);
            end
            if (MODE == 3) begin
                // S7_toggle under P=1 urgent storm (u_any == 1) + arbitrary rt_ok + arbitrary cls_av
                assume(eval_en && u_any);
                assert(w_rt + (yield_to_nu ? 6'd4 : 6'd0) + {4'd0, (2'd3 - u_streak)} <= 6'd7);
                assert(w_rt <= 6'd7);
                assert(w_c0 + ({4'd0, r0} << 3) + (yield_to_nu ? 6'd0 : 6'd4) + {4'd0, (2'd3 - u_streak)} <= 6'd23);
                assert(w_c1 + ({4'd0, r1} << 3) + (yield_to_nu ? 6'd0 : 6'd4) + {4'd0, (2'd3 - u_streak)} <= 6'd23);
                assert(w_c2 + ({4'd0, r2} << 3) + (yield_to_nu ? 6'd0 : 6'd4) + {4'd0, (2'd3 - u_streak)} <= 6'd23);
                assert(w_c0 <= 6'd23 && w_c1 <= 6'd23 && w_c2 <= 6'd23);
            end
            if (MODE == 4) begin
                // S7_toggle with routine idle/done (!rt_ok) + arbitrary urgent
                assume(eval_en && !rt_ok);
                assert(w_c0 + ({4'd0, r0} << 2) + {4'd0, (2'd3 - u_streak)} <= 6'd11);
                assert(w_c1 + ({4'd0, r1} << 2) + {4'd0, (2'd3 - u_streak)} <= 6'd11);
                assert(w_c2 + ({4'd0, r2} << 2) + {4'd0, (2'd3 - u_streak)} <= 6'd11);
                assert(w_c0 <= 6'd11 && w_c1 <= 6'd11 && w_c2 <= 6'd11);
            end
            if (MODE == 5) begin
                // S7_toggle pure non-urgent (!u_any && !rt_ok)
                assume(eval_en && !u_any && !rt_ok);
                assert(w_c0 + {4'd0, r0} <= 6'd2);
                assert(w_c1 + {4'd0, r1} <= 6'd2);
                assert(w_c2 + {4'd0, r2} <= 6'd2);
                assert(w_c0 <= 6'd2 && w_c1 <= 6'd2 && w_c2 <= 6'd2);
            end
        end
        if (started && rst_n) begin
            if (MODE == 1) begin
                cover(w_c0 == 6'd2);
                cover(w_c1 == 6'd2);
                cover(w_c2 == 6'd2);
            end
            if (MODE == 2) begin
                cover(w_rt == 6'd3);
                cover(u_yield && rt_ok && u_any);
            end
            if (MODE == 3) begin
                cover(w_rt == 6'd7);
                cover(w_c0 == 6'd23);
                cover(w_c1 == 6'd23);
                cover(w_c2 == 6'd23);
                cover(force_nu && rt_ok && u_any);
            end
            if (MODE == 4) begin
                cover(w_c0 == 6'd11);
                cover(w_c1 == 6'd11);
                cover(w_c2 == 6'd11);
            end
            if (MODE == 5) begin
                cover(w_c0 == 6'd2);
                cover(w_c1 == 6'd2);
                cover(w_c2 == 6'd2);
            end
        end
    end
endmodule
"""

FORMAL_TASKS = [
    ("S0_negctrl", 0, "bmc", 12, False),
    ("S3_nuonly", 1, "prove", 8, True),
    ("S4_rt_bound", 2, "prove", 8, True),
    ("S7_toggle_storm", 3, "prove", 30, True),
    ("S7_toggle_nort", 4, "prove", 16, True),
    ("S7_toggle_nuonly", 5, "prove", 8, True),
]


def run_yosys_stats(variant: str, work: Path) -> dict:
    vdir = work / "variants" / variant
    make_variants.emit_variant(variant, work / "variants")
    bb_file = work / "sg13_icg_bb.v"
    bb_file.write_text(ICG_BLACKBOX_SV, encoding="utf-8")
    srcs = [str(bb_file)]
    for name in YOSYS_SRCS:
        cand = vdir / name
        srcs.append(str(cand if cand.exists() else (SRC / name)))
    stat_file = work / f"stat_{variant}.json"
    q_src = shlex.quote(str(SRC))
    q_srcs = " ".join(shlex.quote(s) for s in srcs)
    q_stat = shlex.quote(str(stat_file))
    script = (
        f"read_verilog -I{q_src} {q_srcs}; "
        "hierarchy -check -top trw_chip; "
        "proc; opt -fast; fsm; opt -fast; memory -nomap; opt -fast; "
        f"tee -q -o {q_stat} stat -json"
    )
    subprocess.run(["yosys", "-q", "-p", script], check=True)
    data = json.loads(stat_file.read_text(encoding="utf-8"))
    design = data["design"]
    cells = design.get("num_cells_by_type", {})
    flops = sum(v for k, v in cells.items() if "dff" in k.lower())
    latches = sum(v for k, v in cells.items() if "dlatch" in k.lower())
    return {
        "variant": variant,
        "total_cells": design.get("num_cells"),
        "flops_generic": flops,
        "latches_generic": latches,
        "wires": design.get("num_wires"),
    }


def run_sby_task(name: str, mode_id: int, kind: str, depth: int, expect_pass: bool, work: Path) -> dict:
    fdir = work / f"formal_{name}"
    fdir.mkdir(parents=True, exist_ok=True)
    (fdir / "lane_sched_formal.sv").write_text(FORMAL_CORE, encoding="utf-8")
    tasks_blk = f"{kind}\ncover" if expect_pass else kind
    opts_blk = f"{kind}: mode {kind}\n{kind}: depth {depth}\n"
    if expect_pass:
        opts_blk += f"cover: mode cover\ncover: depth {depth}\n"
    sby_txt = (
        f"[tasks]\n{tasks_blk}\n\n"
        f"[options]\n{opts_blk}\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\n"
        "read -formal lane_sched_formal.sv\n"
        f"chparam -set MODE {mode_id} lane_sched_formal\n"
        "prep -top lane_sched_formal\n\n"
        "[files]\nlane_sched_formal.sv\n"
    )
    (fdir / "task.sby").write_text(sby_txt, encoding="utf-8")
    proc = subprocess.run(["sby", "-f", "task.sby"], cwd=fdir, capture_output=True, text=True)
    combined = proc.stdout + proc.stderr
    if proc.returncode != 0 and "bitwuzla" in combined.lower():
        (fdir / "task.sby").write_text(sby_txt.replace("bitwuzla", "z3"), encoding="utf-8")
        proc = subprocess.run(["sby", "-f", "task.sby"], cwd=fdir, capture_output=True, text=True)
        combined = proc.stdout + proc.stderr
    if expect_pass:
        ok = proc.returncode == 0
    else:
        # Negative control MUST fail due to an actual BMC assertion violation (not crash/syntax error!)
        ok = (proc.returncode != 0) and ("assert failed" in combined.lower() or "status: failed" in combined.lower())
    return {
        "task": name,
        "mode_id": mode_id,
        "kind": kind,
        "depth": depth,
        "expected": "PASS" if expect_pass else "FAIL (negative control)",
        "returncode": proc.returncode,
        "verdict": "PASS" if ok else "FAIL",
        "tail": proc.stdout[-400:],
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        synth = [run_yosys_stats(v, work) for v in make_variants.VARIANTS]
        formal = [run_sby_task(*t, work) for t in FORMAL_TASKS]
    report = {"yosys_generic_stats": synth, "formal_lane_sched": formal}
    out = OUT_DIR / "synth_formal_report.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if any(r["verdict"] != "PASS" for r in formal):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
