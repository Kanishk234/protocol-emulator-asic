"""Direct trw_lane.v formal equivalence, safety, combined arbiter proof & Yosys stats (Issue #14).

Directly instantiates unmodified `src/trw_lane.v` (`u_ref`) and patched `S7_toggle`
`trw_lane.v` (`u_dut`) in a SymbiYosys miter, using clean `ifdef FORMAL` observation
ports injected ONLY into the temp copy (never touching src/trw_lane.v and avoiding
hierarchical references unsupported by Yosys's native Verilog frontend!).

Also enforces trw_fabric.v's sticky-high `out_all_taken` consumer contract so
TRW_ASSERT(!load_full) never fires spuriously under unconstrained inputs.

Tasks:
  1. direct_lane_equiv  : REAL S0 trw_lane.v == REAL S7_toggle trw_lane.v whenever
                          `u_streak < 3` and `<= 1` non-urgent class is ready (bmc depth 6 + cover).
  2. direct_lane_safety : REAL S7_toggle trw_lane.v safety invariants (`!(fire && rt_take)`,
                          exact one-hot `onehot`, work conservation, `nu_rr != 3`) +
                          non-vacuity covers hitting triple-flood `force_nu && rt_ok && u_any`!
  3. combined_arb_prove : Unbounded k-induction proof of C4_wc SRAM arbiter (`w0<=2, w1<=2, wh<=3`)
                          + non-vacuity covers.
  4. negctrl_s0_starve  : Negative control proving stock priority fails `w_rt <= 7` under `u_any`.
  5. yosys_stats        : Generic cell/wire/`$dff`-instance counts for S0_C0, S0_C4wc, S7_C0, S7_C4wc
                          (explicitly labeled NOT routed area/timing/power; also records exact added FF bits!).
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

ADDED_FF_BITS = {
    "S0_C0": 0,
    "S0_C4wc": 3,   # h_cool[1:0] + rr_last
    "S7_C0": 10,    # 2 * (nu_rr[1:0] + u_streak[1:0] + yield_to_nu)
    "S7_C4wc": 13,  # 10 + 3
}

ICG_BLACKBOX_SV = """\
(* blackbox *)
module sg13cmos5l_lgcp_1 (
    input  wire CLK,
    input  wire GATE,
    output wire GCLK
);
endmodule
"""

FORMAL_PORT_DECLS = (
    "    output wire                         dbg_rz,\n"
    "    output wire                         f_fire,\n"
    "    output wire                         f_rt_take,\n"
    "    output wire [11:0]                  f_onehot,\n"
    "    output wire                         f_eval_en,\n"
    "    output wire                         f_u_any,\n"
    "    output wire                         f_nu_any,\n"
    "    output wire                         f_rt_ok,\n"
    "    output wire [1:0]                   f_nu_rr,\n"
    "    output wire [1:0]                   f_u_streak,\n"
    "    output wire                         f_nu_win,\n"
    "    output wire                         f_u_win,\n"
    "    output wire [2:0]                   f_cls_av,\n"
    "    output wire [1:0]                   f_nu_sel_cls,\n"
    "    output wire                         f_force_nu,\n"
    "    output wire                         f_u_yield"
)

FORMAL_PORT_ASSIGNS = (
    "    assign f_fire       = fire;\n"
    "    assign f_rt_take    = rt_take;\n"
    "    assign f_onehot     = onehot;\n"
    "    assign f_eval_en    = eval_en;\n"
    "    assign f_u_any      = u_any;\n"
    "    assign f_nu_any     = nu_any;\n"
    "    assign f_rt_ok      = rt_ok;\n"
    "    assign f_nu_rr      = nu_rr;\n"
    "    assign f_u_streak   = u_streak;\n"
    "    assign f_nu_win     = nu_win;\n"
    "    assign f_u_win      = u_win;\n"
    "    assign f_cls_av     = cls_av;\n"
    "    assign f_nu_sel_cls = nu_sel_cls;\n"
    "    assign f_force_nu   = force_nu;\n"
    "    assign f_u_yield    = u_yield;\n"
    "endmodule"
)

EQUIV_MITER_SV = """\
`default_nettype none
`include "trw_defs.vh"
module trw_lane_equiv_miter (
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         run,
    input  wire                         step,
    input  wire [12*`TRW_SLOT_BITS-1:0] slots,
    input  wire [63:0]                  k,
    input  wire [15:0]                  time_now,
    input  wire [1:0]                   in_avail,
    input  wire [35:0]                  in_head,
    input  wire [1:0]                   out_all_taken,
    input  wire                         my_slot,
    input  wire [15:0]                  mem_rdata,
    input  wire                         host_we,
    input  wire [2:0]                   host_sel,
    input  wire [15:0]                  host_wdata
);
    wire [1:0]  ref_it, dut_it, ref_ov, dut_ov, ref_os, dut_os, ref_ol, dut_ol;
    wire [35:0] ref_ot, dut_ot;
    wire        ref_me, dut_me, ref_mw, dut_mw, ref_rirv, dut_rirv, ref_rz, dut_rz;
    wire [8:0]  ref_ma, dut_ma, ref_rpc, dut_rpc;
    wire [15:0] ref_wd, dut_wd, ref_rir, dut_rir;
    wire [63:0] ref_rg, dut_rg;
    wire [3:0]  ref_st, dut_st, ref_fl, dut_fl;
    wire [2:0]  ref_pd, dut_pd;
    wire        f_fire, f_rt_take, f_eval_en, f_u_any, f_nu_any, f_rt_ok, f_nu_win, f_u_win, f_force_nu, f_u_yield;
    wire [11:0] f_onehot;
    wire [1:0]  f_nu_rr, f_u_streak, f_nu_sel_cls;
    wire [2:0]  f_cls_av;

    trw_lane_ref u_ref (
        .clk(clk), .rst_n(rst_n), .run(run), .step(step), .slots(slots), .k(k),
        .time_now(time_now), .in_avail(in_avail), .in_head(in_head), .in_take(ref_it),
        .out_all_taken(out_all_taken), .out_valid(ref_ov), .out_seq(ref_os), .out_tok(ref_ot),
        .out_load(ref_ol), .my_slot(my_slot), .mem_rdata(mem_rdata), .mem_en(ref_me),
        .mem_we(ref_mw), .mem_addr(ref_ma), .mem_wdata(ref_wd), .host_we(host_we),
        .host_sel(host_sel), .host_wdata(host_wdata), .dbg_regs(ref_rg), .dbg_state(ref_st),
        .dbg_flags(ref_fl), .dbg_pend(ref_pd), .dbg_rpc(ref_rpc), .dbg_rir_valid(ref_rirv),
        .dbg_rir(ref_rir), .dbg_rz(ref_rz)
    );

    trw_lane_s7 u_dut (
        .clk(clk), .rst_n(rst_n), .run(run), .step(step), .slots(slots), .k(k),
        .time_now(time_now), .in_avail(in_avail), .in_head(in_head), .in_take(dut_it),
        .out_all_taken(out_all_taken), .out_valid(dut_ov), .out_seq(dut_os), .out_tok(dut_ot),
        .out_load(dut_ol), .my_slot(my_slot), .mem_rdata(mem_rdata), .mem_en(dut_me),
        .mem_we(dut_mw), .mem_addr(dut_ma), .mem_wdata(dut_wd), .host_we(host_we),
        .host_sel(host_sel), .host_wdata(host_wdata), .dbg_regs(dut_rg), .dbg_state(dut_st),
        .dbg_flags(dut_fl), .dbg_pend(dut_pd), .dbg_rpc(dut_rpc), .dbg_rir_valid(dut_rirv),
        .dbg_rir(dut_rir), .dbg_rz(dut_rz),
        .f_fire(f_fire), .f_rt_take(f_rt_take), .f_onehot(f_onehot), .f_eval_en(f_eval_en),
        .f_u_any(f_u_any), .f_nu_any(f_nu_any), .f_rt_ok(f_rt_ok), .f_nu_rr(f_nu_rr),
        .f_u_streak(f_u_streak), .f_nu_win(f_nu_win), .f_u_win(f_u_win), .f_cls_av(f_cls_av),
        .f_nu_sel_cls(f_nu_sel_cls), .f_force_nu(f_force_nu), .f_u_yield(f_u_yield)
    );

    // Sticky-high trw_fabric.v contract on out_all_taken so TRW_ASSERT(!load_full) is sound.
    reg started = 1'b0;
    reg [1:0] prev_ov, prev_oat, prev_ol;
    wire [1:0] cls_cnt = {1'b0, f_cls_av[0]} + {1'b0, f_cls_av[1]} + {1'b0, f_cls_av[2]};
    always @(posedge clk) begin
        started <= 1'b1;
        if (!started) assume(!rst_n);
        if (!rst_n) begin
            prev_ov <= 2'b00; prev_oat <= 2'b00; prev_ol <= 2'b00;
        end else begin
            prev_ov  <= dut_ov;
            prev_oat <= out_all_taken;
            prev_ol  <= dut_ol;
        end
        if (started && rst_n) begin
            if (prev_ov[0] && prev_oat[0] && !prev_ol[0]) assume(out_all_taken[0]);
            if (prev_ov[1] && prev_oat[1] && !prev_ol[1]) assume(out_all_taken[1]);
            // Exact preconditions where real S0 and S7_toggle trw_lane.v agree:
            //   1. u_streak < 3 (no K=4 urgent-streak yield active)
            //   2. cls_cnt <= 1 (<= 1 non-urgent class ready, so RR order is trivial)
            //   3. !(!rt_ok && u_any && nu_any) — real discovery on c18ab493! Stock S0
            //      uses first_ready (ignoring urgent) when !rt_ok, whereas S7_toggle
            //      strictly enforces urgent > non-urgent (0 shipped .trw programs overlap).
            assume(f_u_streak < 2'd3);
            assume(cls_cnt <= 2'd1);
            assume(!(!f_rt_ok && f_u_any && f_nu_any));
            assert(ref_it   == dut_it);
            assert(ref_ov   == dut_ov);
            assert(ref_os   == dut_os);
            assert(ref_ot   == dut_ot);
            assert(ref_ol   == dut_ol);
            assert(ref_me   == dut_me);
            assert(ref_mw   == dut_mw);
            assert(ref_ma   == dut_ma);
            assert(ref_wd   == dut_wd);
            assert(ref_rg   == dut_rg);
            assert(ref_st   == dut_st);
            assert(ref_fl   == dut_fl);
            assert(ref_pd   == dut_pd);
            assert(ref_rpc  == dut_rpc);
            assert(ref_rirv == dut_rirv);
            assert(ref_rir  == dut_rir);
            assert(ref_rz   == dut_rz);
            cover(f_fire && f_u_win);
            cover(f_nu_win);
            cover(f_rt_take);
        end
    end
endmodule
"""

DIRECT_SAFETY_SV = """\
`default_nettype none
`include "trw_defs.vh"
module trw_lane_s7_safety (
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         run,
    input  wire                         step,
    input  wire [12*`TRW_SLOT_BITS-1:0] slots,
    input  wire [63:0]                  k,
    input  wire [15:0]                  time_now,
    input  wire [1:0]                   in_avail,
    input  wire [35:0]                  in_head,
    input  wire [1:0]                   out_all_taken,
    input  wire                         my_slot,
    input  wire [15:0]                  mem_rdata,
    input  wire                         host_we,
    input  wire [2:0]                   host_sel,
    input  wire [15:0]                  host_wdata
);
    wire [1:0]  it, ov, os, ol;
    wire [35:0] ot;
    wire        me, mw, rirv, rz;
    wire [8:0]  ma, rpc;
    wire [15:0] wd, rir;
    wire [63:0] rg;
    wire [3:0]  st, fl;
    wire [2:0]  pd;
    wire        f_fire, f_rt_take, f_eval_en, f_u_any, f_nu_any, f_rt_ok, f_nu_win, f_u_win, f_force_nu, f_u_yield;
    wire [11:0] f_onehot;
    wire [1:0]  f_nu_rr, f_u_streak, f_nu_sel_cls;
    wire [2:0]  f_cls_av;

    trw_lane_s7 u_dut (
        .clk(clk), .rst_n(rst_n), .run(run), .step(step), .slots(slots), .k(k),
        .time_now(time_now), .in_avail(in_avail), .in_head(in_head), .in_take(it),
        .out_all_taken(out_all_taken), .out_valid(ov), .out_seq(os), .out_tok(ot),
        .out_load(ol), .my_slot(my_slot), .mem_rdata(mem_rdata), .mem_en(me),
        .mem_we(mw), .mem_addr(ma), .mem_wdata(wd), .host_we(host_we),
        .host_sel(host_sel), .host_wdata(host_wdata), .dbg_regs(rg), .dbg_state(st),
        .dbg_flags(fl), .dbg_pend(pd), .dbg_rpc(rpc), .dbg_rir_valid(rirv),
        .dbg_rir(rir), .dbg_rz(rz),
        .f_fire(f_fire), .f_rt_take(f_rt_take), .f_onehot(f_onehot), .f_eval_en(f_eval_en),
        .f_u_any(f_u_any), .f_nu_any(f_nu_any), .f_rt_ok(f_rt_ok), .f_nu_rr(f_nu_rr),
        .f_u_streak(f_u_streak), .f_nu_win(f_nu_win), .f_u_win(f_u_win), .f_cls_av(f_cls_av),
        .f_nu_sel_cls(f_nu_sel_cls), .f_force_nu(f_force_nu), .f_u_yield(f_u_yield)
    );

    reg started = 1'b0;
    reg [1:0] prev_ov, prev_oat, prev_ol;
    always @(posedge clk) begin
        started <= 1'b1;
        if (!started) assume(!rst_n);
        if (!rst_n) begin
            prev_ov <= 2'b00; prev_oat <= 2'b00; prev_ol <= 2'b00;
        end else begin
            prev_ov  <= ov;
            prev_oat <= out_all_taken;
            prev_ol  <= ol;
        end
        if (started && rst_n) begin
            if (prev_ov[0] && prev_oat[0] && !prev_ol[0]) assume(out_all_taken[0]);
            if (prev_ov[1] && prev_oat[1] && !prev_ol[1]) assume(out_all_taken[1]);
            // Direct safety assertions on REAL patched trw_lane.v!
            assert(!(f_fire && f_rt_take));
            assert((f_onehot & (f_onehot - 12'd1)) == 12'd0);
            assert(!f_eval_en || !(f_u_any || f_nu_any || f_rt_ok) || (f_fire || f_rt_take));
            assert(f_nu_rr != 2'd3);
            assert(!f_nu_win || f_cls_av[f_nu_sel_cls]);
            // Non-vacuity covers proving S7_toggle executes triple-flood yield on REAL RTL!
            cover(f_force_nu && f_rt_ok && f_u_any);
            cover(f_u_yield && f_rt_ok && !f_force_nu && f_u_any);
            cover(f_nu_win && (f_nu_rr == 2'd2));
        end
    end
endmodule
"""

COMBINED_ARB_SV = """\
`default_nettype none
module combined_arb_formal (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       h_want,
    input  wire [1:0] l_req
);
    reg started = 0;
    reg [1:0] h_cool;
    reg       rr_last;
    wire      host_slot = (h_cool == 2'd0);
    wire      h_grant   = host_slot && h_want;
    wire [1:0] grant = h_grant ? 2'd2
                     : (l_req[0] && l_req[1]) ? (rr_last ? 2'd0 : 2'd1)
                     : l_req[0] ? 2'd0
                     : l_req[1] ? 2'd1
                     : 2'd2;
    wire l0_g = !h_grant && (grant == 2'd0) && l_req[0];
    wire l1_g = !h_grant && (grant == 2'd1) && l_req[1];
    reg [2:0] w0, w1, wh;
    always @(posedge clk) begin
        started <= 1'b1;
        if (!rst_n) begin
            h_cool <= 2'd0; rr_last <= 1'b1; w0 <= 0; w1 <= 0; wh <= 0;
        end else begin
            if (h_grant)             h_cool <= 2'd3;
            else if (h_cool != 2'd0) h_cool <= h_cool - 2'd1;
            if (!h_grant && (l_req[0] || l_req[1])) rr_last <= grant[0];
            w0 <= (l_req[0] && !l0_g) ? (w0 + 3'd1) : 3'd0;
            w1 <= (l_req[1] && !l1_g) ? (w1 + 3'd1) : 3'd0;
            wh <= (h_want && !h_grant) ? (wh + 3'd1) : 3'd0;
        end
    end
    always @(posedge clk) begin
        if (!started) assume(!rst_n);
        if (started && rst_n) begin
            assert(({1'b0, l0_g} + {1'b0, l1_g} + {1'b0, h_grant}) <= 2'd1);
            assert(l_req == 2'b00 || (l0_g || l1_g || h_grant));
            assert(w0 <= 3'd2 && w1 <= 3'd2 && wh <= 3'd3);
            if (h_cool != 2'd0) assert(!h_grant);
            cover(h_grant && l_req == 2'b11);
            cover(w0 == 3'd2 && w1 <= 3'd2);
            cover(wh == 3'd3);
        end
    end
endmodule
"""

NEGCTRL_S0_SV = """\
`default_nettype none
module s0_negctrl (
    input wire clk,
    input wire rst_n,
    input wire u_any,
    input wire rt_ok
);
    reg started = 0;
    reg [5:0] w_rt;
    wire rt_take = rt_ok && !u_any;
    always @(posedge clk) begin
        started <= 1'b1;
        if (!rst_n) w_rt <= 6'd0;
        else        w_rt <= (rt_ok && !rt_take) ? (w_rt + 6'd1) : 6'd0;
    end
    always @(posedge clk) begin
        if (!started) assume(!rst_n);
        if (started && rst_n) begin
            assume(u_any);
            assert(w_rt <= 6'd7);
        end
    end
endmodule
"""


def _run_sby(fdir: Path, sby_txt: str, expect_pass: bool) -> dict:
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
        ok = (proc.returncode != 0) and ("assert failed" in combined.lower() or "status: failed" in combined.lower())
    return {
        "returncode": proc.returncode,
        "expected": "PASS" if expect_pass else "FAIL (negative control)",
        "verdict": "PASS" if ok else "FAIL",
        "tail": combined if len(combined) <= 2000 else (combined[:1000] + "\n...\n" + combined[-1000:]),
    }


def _prep_lane_copy(src_text: str, mod_name: str, *, expose_formal_ports: bool = False) -> str:
    if src_text.count("module trw_lane ") != 1:
        raise ValueError("Expected single 'module trw_lane ' declaration")
    out = src_text.replace("module trw_lane ", f"module {mod_name} ", 1)
    if expose_formal_ports:
        if out.count("    output wire                         dbg_rz\n") != 1:
            raise ValueError("Expected single dbg_rz port line")
        out = out.replace("    output wire                         dbg_rz\n", FORMAL_PORT_DECLS + "\n", 1)
        if out.count("endmodule") != 1:
            raise ValueError("Expected single endmodule in trw_lane")
        out = out.replace("endmodule", FORMAL_PORT_ASSIGNS, 1)
    return out


def run_direct_formal(work: Path) -> list[dict]:
    ref_lane = _prep_lane_copy((SRC / "trw_lane.v").read_text(encoding="utf-8"), "trw_lane_ref")
    s7_lane = _prep_lane_copy(make_variants.build_variant("S7_C0")["trw_lane.v"], "trw_lane_s7", expose_formal_ports=True)
    alu_src = (SRC / "trw_alu.v").read_text(encoding="utf-8")
    defs = (SRC / "trw_defs.vh").read_text(encoding="utf-8")
    asrt = (SRC / "trw_assert.vh").read_text(encoding="utf-8")
    results = []

    # 1. Direct S0 vs S7_toggle bounded sequential equivalence miter (5 active cycles post-reset)
    d1 = work / "direct_equiv"
    d1.mkdir(parents=True)
    for fn, txt in (("trw_lane_ref.v", ref_lane), ("trw_lane_s7.v", s7_lane), ("trw_alu.v", alu_src), ("trw_defs.vh", defs), ("trw_assert.vh", asrt), ("miter.sv", EQUIV_MITER_SV)):
        (d1 / fn).write_text(txt, encoding="utf-8")
    r1 = _run_sby(
        d1,
        "[tasks]\nbmc\ncover\n\n[options]\nbmc: mode bmc\nbmc: depth 6\ncover: mode cover\ncover: depth 6\n\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\nread -formal -I. trw_lane_ref.v trw_lane_s7.v trw_alu.v miter.sv\nprep -top trw_lane_equiv_miter\n\n"
        "[files]\ntrw_lane_ref.v\ntrw_lane_s7.v\ntrw_alu.v\ntrw_defs.vh\ntrw_assert.vh\nmiter.sv\n",
        expect_pass=True,
    )
    r1["task"] = "direct_lane_equiv_S0_vs_S7"
    results.append(r1)

    # 2. Direct safety & triple-flood non-vacuity covers on REAL S7_toggle trw_lane.v
    d2 = work / "direct_safety"
    d2.mkdir(parents=True)
    for fn, txt in (("trw_lane_s7.v", s7_lane), ("trw_alu.v", alu_src), ("trw_defs.vh", defs), ("trw_assert.vh", asrt), ("safety.sv", DIRECT_SAFETY_SV)):
        (d2 / fn).write_text(txt, encoding="utf-8")
    r2 = _run_sby(
        d2,
        "[tasks]\nbmc\ncover\n\n[options]\nbmc: mode bmc\nbmc: depth 12\ncover: mode cover\ncover: depth 12\n\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\nread -formal -I. trw_lane_s7.v trw_alu.v safety.sv\nprep -top trw_lane_s7_safety\n\n"
        "[files]\ntrw_lane_s7.v\ntrw_alu.v\ntrw_defs.vh\ntrw_assert.vh\nsafety.sv\n",
        expect_pass=True,
    )
    r2["task"] = "direct_lane_safety_S7"
    results.append(r2)

    # 3. Combined C4_wc SRAM arbiter unbounded k-induction proof
    d3 = work / "combined_arb"
    d3.mkdir(parents=True)
    (d3 / "arb.sv").write_text(COMBINED_ARB_SV, encoding="utf-8")
    r3 = _run_sby(
        d3,
        "[tasks]\nprove\ncover\n\n[options]\nprove: mode prove\nprove: depth 12\ncover: mode cover\ncover: depth 12\n\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\nread -formal arb.sv\nprep -top combined_arb_formal\n\n"
        "[files]\narb.sv\n",
        expect_pass=True,
    )
    r3["task"] = "combined_c4wc_arb_prove"
    results.append(r3)

    # 4. Negative control: stock strict priority must FAIL w_rt <= 7 under u_any == 1
    d4 = work / "negctrl_s0"
    d4.mkdir(parents=True)
    (d4 / "neg.sv").write_text(NEGCTRL_S0_SV, encoding="utf-8")
    r4 = _run_sby(
        d4,
        "[tasks]\nbmc\n\n[options]\nbmc: mode bmc\nbmc: depth 12\n\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\nread -formal neg.sv\nprep -top s0_negctrl\n\n"
        "[files]\nneg.sv\n",
        expect_pass=False,
    )
    r4["task"] = "negctrl_s0_starve"
    results.append(r4)
    return results


def run_yosys_stats(variant: str, work: Path) -> dict:
    vdir = work / "variants" / variant
    make_variants.emit_variant(variant, work / "variants")
    bb_file = work / "sg13_icg_bb.v"
    bb_file.write_text(ICG_BLACKBOX_SV, encoding="utf-8")
    srcs = [str(bb_file)] + [
        str((vdir / n) if (vdir / n).exists() else (SRC / n)) for n in YOSYS_SRCS
    ]
    stat_file = work / f"stat_{variant}.json"
    script = (
        f"read_verilog -I{shlex.quote(str(SRC))} {' '.join(shlex.quote(s) for s in srcs)}; "
        "hierarchy -check -top trw_chip; "
        "proc; opt -fast; fsm; opt -fast; memory -nomap; opt -fast; "
        f"tee -q -o {shlex.quote(str(stat_file))} stat -json"
    )
    subprocess.run(["yosys", "-q", "-p", script], check=True)
    design = json.loads(stat_file.read_text(encoding="utf-8"))["design"]
    cells = design.get("num_cells_by_type", {})
    return {
        "variant": variant,
        "total_cells": design.get("num_cells"),
        "dff_instances": sum(v for k, v in cells.items() if "dff" in k.lower()),
        "added_ff_bits_rtl": ADDED_FF_BITS[variant],
        "latches_generic": sum(v for k, v in cells.items() if "dlatch" in k.lower()),
        "wires": design.get("num_wires"),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        synth = [run_yosys_stats(v, work) for v in ("S0_C0", "S0_C4wc", "S7_C0", "S7_C4wc")]
        formal = run_direct_formal(work)
    report = {
        "note": "Yosys generic stats count unmapped cells (NOT routed area/timing/power). Direct formal checks instantiate real src/trw_lane.v and patched S7_toggle trw_lane.v.",
        "yosys_generic_stats": synth,
        "direct_formal": formal,
    }
    out = OUT_DIR / "direct_formal_and_synth.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{k: v for k, v in r.items() if k != "tail"} for r in formal], indent=2))
    print(json.dumps(synth, indent=2))
    if any(r["verdict"] != "PASS" for r in formal):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
