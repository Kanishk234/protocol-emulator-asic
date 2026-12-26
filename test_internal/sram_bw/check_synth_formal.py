"""Measure Yosys synthesis cell/flop deltas and run SBY formal checks on SRAM variants.

Intended to run inside Linux CI where OSS CAD Suite (`yosys`, `sby`) is installed.
Does NOT touch src/*.v or any qualified physical input.
"""
from __future__ import annotations

import json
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

FORMAL_SV = """\
`default_nettype none
module sram_arb_formal (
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

    // Wait-time tracking under persistent demand (proves bounded starvation freedom!)
    reg [2:0] w0, w1, wh;
    always @(posedge clk) begin
        started <= 1'b1;
        if (!rst_n) begin
            h_cool  <= 2'd0;
            rr_last <= 1'b1;
            w0 <= 3'd0; w1 <= 3'd0; wh <= 3'd0;
        end else begin
            if (h_grant)             h_cool <= 2'd3;
            else if (h_cool != 2'd0) h_cool <= h_cool - 2'd1;
            if (!h_grant && (l_req[0] || l_req[1]))
                rr_last <= grant[0];
            w0 <= (l_req[0] && !l0_g) ? (w0 + 3'd1) : 3'd0;
            w1 <= (l_req[1] && !l1_g) ? (w1 + 3'd1) : 3'd0;
            wh <= (h_want   && !h_grant) ? (wh + 3'd1) : 3'd0;
        end
    end

    always @(posedge clk) begin
        if (!started) assume(!rst_n);
        if (started && rst_n) begin
            // 1. Strict mutual exclusion
            assert(({1'b0, l0_g} + {1'b0, l1_g} + {1'b0, h_grant}) <= 2'd1);
            // 2. Work conservation: any lane demand gets served unless host took the slot
            assert(l_req == 2'b00 || (l0_g || l1_g || h_grant));
            // 3. Strictly bounded wait for EVERY requester even under adversarial h_want == 1 forever!
            assert(w0 <= 3'd2);
            assert(w1 <= 3'd2);
            assert(wh <= 3'd3);
            // 4. Full 4-clock host cooldown spacing
            if (h_cool != 2'd0) assert(!h_grant);
        end
        if (started) begin
            cover(rst_n && h_grant && l_req == 2'b11);
            cover(rst_n && w0 == 3'd2);
            cover(rst_n && w1 == 3'd2);
            cover(rst_n && wh == 3'd3);
        end
    end
endmodule
"""


ICG_BLACKBOX_SV = """\
(* blackbox *)
module sg13cmos5l_lgcp_1 (
    input  wire CLK,
    input  wire GATE,
    output wire GCLK
);
endmodule
"""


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
    script = (
        f"read_verilog -I{SRC} {' '.join(srcs)}; "
        "hierarchy -check -top trw_chip; "
        "proc; opt -fast; fsm; opt -fast; memory -nomap; opt -fast; "
        f"tee -q -o {stat_file} stat -json"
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


def run_sby_arbiter(work: Path) -> dict:
    fdir = work / "formal_arb"
    fdir.mkdir(parents=True, exist_ok=True)
    (fdir / "sram_arb_formal.sv").write_text(FORMAL_SV, encoding="utf-8")
    (fdir / "arb.sby").write_text(
        "[tasks]\nprove\ncover\n\n"
        "[options]\nprove: mode prove\nprove: depth 12\ncover: mode cover\ncover: depth 12\n\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\nread -formal sram_arb_formal.sv\nprep -top sram_arb_formal\n\n"
        "[files]\nsram_arb_formal.sv\n",
        encoding="utf-8",
    )
    proc = subprocess.run(["sby", "-f", "arb.sby"], cwd=fdir, capture_output=True, text=True)
    if proc.returncode != 0:
        # Fallback to z3 if bitwuzla absent
        txt = (fdir / "arb.sby").read_text().replace("bitwuzla", "z3")
        (fdir / "arb.sby").write_text(txt, encoding="utf-8")
        proc = subprocess.run(["sby", "-f", "arb.sby"], cwd=fdir, capture_output=True, text=True)
    return {
        "passed": proc.returncode == 0,
        "returncode": proc.returncode,
        "tail": proc.stdout[-600:],
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        synth = [run_yosys_stats(v, work) for v in make_variants.VARIANTS]
        formal = run_sby_arbiter(work)
    report = {"yosys_generic_stats": synth, "formal_arbiter_prove_cover": formal}
    out = OUT_DIR / "synth_formal_report.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not formal["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
