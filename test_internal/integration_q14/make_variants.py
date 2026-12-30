"""Generate isolated Issue #14 cross-feature integration variants from unmodified src/.

Never edits src/*.v (keeps qualified physical inputs hash-locked in repo_audit.py).
Variants:
  S0_C0   : unmodified stock trw_chip.v + trw_lane.v (control)
  S0_C4wc : stock lane + Issue #10 C4_wc SRAM arbiter & 1-ahead fetch
  S7_C0   : Issue #11 S7_toggle lane + stock mod-4 SRAM arbiter
  S7_C4wc : COMBINED candidate — Issue #11 S7_toggle lane + Issue #10 C4_wc SRAM
  S2_neg  : NEGATIVE CONTROL — blind per-slot RR (corrupts same-state catch-alls!)
"""
from __future__ import annotations

import argparse
import difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
PATCH_DIR = Path(__file__).resolve().parent / "patches"

VARIANTS = ("S0_C0", "S0_C4wc", "S7_C0", "S7_C4wc", "S2_neg")

RT_FET_OK_EXPR = (
    "wire rt_fet_ok = !ex_rt || ex_ld || (!rt_ctl)\n"
    "                   || (rt_sub == `TRW_RT_SUB_LDI)\n"
    "                   || (rt_sub == `TRW_RT_SUB_LDIH)\n"
    "                   || (rt_sub == `TRW_RT_SUB_OUT)\n"
    "                   || ((rt_sub == `TRW_RT_SUB_SYS) && (rt_fn != `TRW_SYS_RET));\n"
)


def _sub_once(text: str, old: str, new: str, label: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise ValueError(f"{label}: expected 1 match, got {cnt}")
    return text.replace(old, new, 1)


def _patch_lane_s2(lane: str) -> str:
    lane = _sub_once(
        lane,
        "    reg [1:0]    ret;       // what mem_rdata holds this clock: 0 nothing, 1 fetch, 2 entry, 3 LD data",
        "    reg [1:0]    ret;       // what mem_rdata holds this clock: 0 nothing, 1 fetch, 2 entry, 3 LD data\n"
        "    reg [11:0]   slot_mask; // NEGATIVE CONTROL S2: per-slot non-urgent RR mask",
        "S2 state",
    )
    lane = _sub_once(
        lane,
        "    wire [11:0] urgent_ready = ready & urgent;\n"
        "    wire [11:0] first_ready = ready & (~ready + 12'd1);\n"
        "    wire [11:0] first_urgent = urgent_ready & (~urgent_ready + 12'd1);\n"
        "    wire [11:0] onehot = rt_ok ? first_urgent : first_ready;\n"
        "    wire fire = rt_ok ? (|urgent_ready) : (|ready);\n"
        "    wire rt_take = rt_ok && !fire;",
        "    wire [11:0] urgent_ready = ready & urgent;\n"
        "    wire [11:0] nu_ready     = ready & ~urgent;\n"
        "    wire [11:0] nu_masked    = nu_ready & slot_mask;\n"
        "    wire [11:0] first_nu_m   = nu_masked & (~nu_masked + 12'd1);\n"
        "    wire [11:0] first_nu_u   = nu_ready & (~nu_ready + 12'd1);\n"
        "    wire [11:0] nu_onehot    = (|nu_masked) ? first_nu_m : first_nu_u;\n"
        "    wire [11:0] first_urgent = urgent_ready & (~urgent_ready + 12'd1);\n"
        "    wire        u_any        = |urgent_ready;\n"
        "    wire        nu_any       = |nu_ready;\n"
        "    wire        nu_win       = !rt_ok && !u_any && nu_any;\n"
        "    wire        fire         = u_any || nu_win;\n"
        "    wire [11:0] onehot       = u_any ? first_urgent : nu_onehot;\n"
        "    wire        rt_take      = rt_ok && !fire;",
        "S2 select",
    )
    lane = _sub_once(
        lane,
        "            ret       <= 2'd0;",
        "            ret       <= 2'd0;\n            slot_mask <= 12'hFFF;",
        "S2 reset",
    )
    lane = _sub_once(
        lane,
        "            // ---- EVAL static updates (L4, L6)",
        "            if (nu_win)\n"
        "                slot_mask <= ~((nu_onehot - 12'd1) | nu_onehot);\n\n"
        "            // ---- EVAL static updates (L4, L6)",
        "S2 update",
    )
    return lane


def _patch_lane_s7_toggle(lane: str) -> str:
    lane = _sub_once(
        lane,
        "    reg [1:0]    ret;       // what mem_rdata holds this clock: 0 nothing, 1 fetch, 2 entry, 3 LD data",
        "    reg [1:0]    ret;       // what mem_rdata holds this clock: 0 nothing, 1 fetch, 2 entry, 3 LD data\n"
        "    reg [1:0]    nu_rr;       // Issue #11: 3-class non-urgent RR (0=I0, 1=I1, 2=OTHER)\n"
        "    reg [1:0]    u_streak;    // Issue #11: consecutive urgent grant counter (0..3)\n"
        "    reg          yield_to_nu; // Issue #11: alternates rt vs nu on u_yield cycles",
        "S7 state",
    )
    lane = _sub_once(
        lane,
        "    wire [11:0] ready, urgent;",
        "    wire [11:0] ready, urgent, cls_i0, cls_i1, cls_ot;",
        "S7 class wires",
    )
    lane = _sub_once(
        lane,
        "            assign urgent[i] = s[`TRW_SLOT_U_LSB];",
        "            assign urgent[i] = s[`TRW_SLOT_U_LSB];\n"
        "            assign cls_i0[i] = (asrc == `TRW_ASRC_I0);\n"
        "            assign cls_i1[i] = (asrc == `TRW_ASRC_I1);\n"
        "            assign cls_ot[i] = !a_in;",
        "S7 class assign",
    )
    lane = _sub_once(
        lane,
        "    wire [11:0] urgent_ready = ready & urgent;\n"
        "    wire [11:0] first_ready = ready & (~ready + 12'd1);\n"
        "    wire [11:0] first_urgent = urgent_ready & (~urgent_ready + 12'd1);\n"
        "    wire [11:0] onehot = rt_ok ? first_urgent : first_ready;\n"
        "    wire fire = rt_ok ? (|urgent_ready) : (|ready);\n"
        "    wire rt_take = rt_ok && !fire;",
        "    // Compute urgent and 3-class non-urgent winners IN PARALLEL before late rt_ok.\n"
        "    wire [11:0] urgent_ready = ready & urgent;\n"
        "    wire [11:0] nu_ready     = ready & ~urgent;\n"
        "    wire [11:0] r_i0         = nu_ready & cls_i0;\n"
        "    wire [11:0] r_i1         = nu_ready & cls_i1;\n"
        "    wire [11:0] r_ot         = nu_ready & cls_ot;\n"
        "    wire [11:0] first_urgent = urgent_ready & (~urgent_ready + 12'd1);\n"
        "    wire [11:0] first_i0     = r_i0 & (~r_i0 + 12'd1);\n"
        "    wire [11:0] first_i1     = r_i1 & (~r_i1 + 12'd1);\n"
        "    wire [11:0] first_ot     = r_ot & (~r_ot + 12'd1);\n"
        "    wire [2:0]  cls_av       = {|r_ot, |r_i1, |r_i0};\n"
        "    wire        u_any        = |urgent_ready;\n"
        "    wire        nu_any       = |cls_av;\n"
        "    reg  [1:0]  nu_sel_cls;\n"
        "    reg  [11:0] nu_onehot;\n"
        "    always @* begin\n"
        "        case (nu_rr)\n"
        "            2'd1: begin\n"
        "                if      (cls_av[1]) begin nu_sel_cls = 2'd1; nu_onehot = first_i1; end\n"
        "                else if (cls_av[2]) begin nu_sel_cls = 2'd2; nu_onehot = first_ot; end\n"
        "                else                begin nu_sel_cls = 2'd0; nu_onehot = first_i0; end\n"
        "            end\n"
        "            2'd2: begin\n"
        "                if      (cls_av[2]) begin nu_sel_cls = 2'd2; nu_onehot = first_ot; end\n"
        "                else if (cls_av[0]) begin nu_sel_cls = 2'd0; nu_onehot = first_i0; end\n"
        "                else                begin nu_sel_cls = 2'd1; nu_onehot = first_i1; end\n"
        "            end\n"
        "            default: begin\n"
        "                if      (cls_av[0]) begin nu_sel_cls = 2'd0; nu_onehot = first_i0; end\n"
        "                else if (cls_av[1]) begin nu_sel_cls = 2'd1; nu_onehot = first_i1; end\n"
        "                else                begin nu_sel_cls = 2'd2; nu_onehot = first_ot; end\n"
        "            end\n"
        "        endcase\n"
        "    end\n"
        "    wire        u_yield  = (u_streak == 2'd3) && (rt_ok || nu_any);\n"
        "    wire        force_nu = u_yield && nu_any && (!rt_ok || yield_to_nu);\n"
        "    wire        u_win    = u_any && !u_yield;\n"
        "    wire        nu_win   = nu_any && (force_nu || (!rt_ok && !u_any));\n"
        "    wire        fire     = u_win || nu_win;\n"
        "    wire [11:0] onehot   = u_win ? first_urgent : nu_onehot;\n"
        "    wire        rt_take  = rt_ok && !fire;",
        "S7 select",
    )
    lane = _sub_once(
        lane,
        "            ret       <= 2'd0;",
        "            ret         <= 2'd0;\n"
        "            nu_rr       <= 2'd0;\n"
        "            u_streak    <= 2'd0;\n"
        "            yield_to_nu <= 1'b0;",
        "S7 reset",
    )
    lane = _sub_once(
        lane,
        "            // ---- EVAL static updates (L4, L6)",
        "            // ---- Issue #11 commit-only scheduling state updates\n"
        "            if (nu_win)\n"
        "                nu_rr <= (nu_sel_cls == 2'd2) ? 2'd0 : (nu_sel_cls + 2'd1);\n"
        "            if (eval_en) begin\n"
        "                if (u_win)\n"
        "                    u_streak <= (u_streak == 2'd3) ? 2'd3 : (u_streak + 2'd1);\n"
        "                else\n"
        "                    u_streak <= 2'd0;\n"
        "                if (u_yield && rt_ok && nu_any)\n"
        "                    yield_to_nu <= ~yield_to_nu;\n"
        "            end\n\n"
        "            // ---- EVAL static updates (L4, L6)",
        "S7 update",
    )
    return lane


def _patch_sram_c4wc(chip: str, lane: str) -> tuple[str, str]:
    lane = _sub_once(
        lane,
        "    output wire                         mem_en,",
        "    output wire                         mem_req,\n"
        "    output wire                         mem_en,",
        "C4_wc mem_req port",
    )
    lane = _sub_once(
        lane,
        "    wire   do_fet = mem_go && !acc_v && rb && !st_v && !ex_rt;         // R2",
        "    " + RT_FET_OK_EXPR +
        "    wire   do_fet = mem_go && !acc_v && rb && !st_v && (ret != 2'd2) && rt_fet_ok; // R2\n"
        "    assign mem_req = eval_en && (acc_v || (rb && !st_v && (ret != 2'd2) && rt_fet_ok));",
        "C4_wc do_fet",
    )
    chip = _sub_once(
        chip,
        "    wire [1:0] slot = tnow[1:0];",
        "    reg  [1:0] h_cool;\n"
        "    reg        rr_last;\n"
        "    wire       host_slot = (h_cool == 2'd0);\n"
        "    wire       h_grant   = h_en;\n"
        "    wire [NL-1:0] l_req;\n"
        "    wire [1:0] slot = h_grant ? 2'd2\n"
        "                    : (l_req[0] && l_req[1]) ? (rr_last ? 2'd0 : 2'd1)\n"
        "                    : l_req[0] ? 2'd0\n"
        "                    : l_req[1] ? 2'd1\n"
        "                    : 2'd2;\n"
        "    always @(posedge clk) begin\n"
        "        if (!rst_n) begin\n"
        "            h_cool  <= 2'd0;\n"
        "            rr_last <= 1'b1;\n"
        "        end else begin\n"
        "            if (h_grant)             h_cool <= 2'd3;\n"
        "            else if (h_cool != 2'd0) h_cool <= h_cool - 2'd1;\n"
        "            if (!h_grant && (l_req[0] || l_req[1]))\n"
        "                rr_last <= slot[0];\n"
        "        end\n"
        "    end",
        "C4_wc arbiter",
    )
    chip = _sub_once(chip, ".host_slot (slot == 2'd3),", ".host_slot (host_slot),", "C4_wc host_slot")
    chip = _sub_once(
        chip,
        ".my_slot (slot == k), .mem_rdata (s_rdata), .mem_en (l_en[k]),",
        ".my_slot (!h_grant && (slot == k)), .mem_rdata (s_rdata), .mem_req (l_req[k]), .mem_en (l_en[k]),",
        "C4_wc my_slot",
    )
    chip = _sub_once(
        chip,
        "        for (j = 0; j < NL; j = j + 1)\n"
        "            if ({30'd0, slot} == j) begin",
        "        if (!h_grant)\n"
        "            for (j = 0; j < NL; j = j + 1)\n"
        "                if ({30'd0, slot} == j) begin",
        "C4_wc sram_mux",
    )
    return chip, lane


def build_variant(variant: str) -> dict[str, str]:
    chip = (SRC / "trw_chip.v").read_text(encoding="utf-8")
    lane = (SRC / "trw_lane.v").read_text(encoding="utf-8")
    if variant == "S0_C0":
        return {}
    if variant == "S0_C4wc":
        c, l = _patch_sram_c4wc(chip, lane)
        return {"trw_chip.v": c, "trw_lane.v": l}
    if variant == "S7_C0":
        return {"trw_lane.v": _patch_lane_s7_toggle(lane)}
    if variant == "S7_C4wc":
        c, l = _patch_sram_c4wc(chip, _patch_lane_s7_toggle(lane))
        return {"trw_chip.v": c, "trw_lane.v": l}
    if variant == "S2_neg":
        return {"trw_lane.v": _patch_lane_s2(lane)}
    raise ValueError(f"Unknown variant {variant!r}")


def write_patches() -> None:
    PATCH_DIR.mkdir(parents=True, exist_ok=True)
    for variant in ("S0_C4wc", "S7_C0", "S7_C4wc"):
        files = build_variant(variant)
        chunks = []
        for name, new_text in files.items():
            old_text = (SRC / name).read_text(encoding="utf-8")
            chunks.append(
                "".join(
                    difflib.unified_diff(
                        old_text.splitlines(keepends=True),
                        new_text.splitlines(keepends=True),
                        fromfile=f"a/src/{name}",
                        tofile=f"b/src/{name}",
                    )
                )
            )
        (PATCH_DIR / f"{variant}.patch").write_text("".join(chunks), encoding="utf-8", newline="\n")


def emit_variant(variant: str, out_dir: Path) -> None:
    vdir = out_dir / variant
    vdir.mkdir(parents=True, exist_ok=True)
    for name, text in build_variant(variant).items():
        (vdir / name).write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", choices=VARIANTS, help="Emit one variant override dir")
    ap.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "sim_build" / "variants")
    ap.add_argument("--write-patches", action="store_true", help="Regenerate patches/*.patch")
    args = ap.parse_args()
    if args.write_patches:
        write_patches()
        print(f"Wrote patches to {PATCH_DIR}")
    if args.variant:
        emit_variant(args.variant, args.out_dir)
        print(f"Emitted variant {args.variant} into {args.out_dir / args.variant}")


if __name__ == "__main__":
    main()
