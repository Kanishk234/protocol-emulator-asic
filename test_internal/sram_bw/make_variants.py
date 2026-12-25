"""Generate isolated SRAM-bandwidth RTL experiment variants from unmodified src/.

Never edits src/*.v (keeps qualified physical inputs hash-locked in repo_audit.py).
Writes patched copies into `<out_dir>/<variant>/` (default: `sim_build/rtl_variants`)
and deterministic unified diffs into `test_internal/sram_bw/patches/`.

Variants:
  C0      : unmodified stock src/trw_chip.v + src/trw_lane.v (mod-4, !ex_rt)
  C2      : fixed 3-slot TDM [L0, L1, HOST], unchanged trw_lane.v
  C3      : work-conserving HOST(cooldown=4) > RR(L0, L1), unchanged fetch rule
  C4_mod2 : mod-2 [L0, L1] + host steal(cooldown=4) + non-spec 1-ahead fetch
  C4_wc   : work-conserving HOST(cooldown=4) > RR(L0, L1) + non-spec 1-ahead fetch
"""
from __future__ import annotations

import argparse
import difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
PATCH_DIR = Path(__file__).resolve().parent / "patches"

VARIANTS = ("C0", "C2", "C3", "C4_mod2", "C4_wc")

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


def build_variant(variant: str) -> dict[str, str]:
    chip = (SRC / "trw_chip.v").read_text(encoding="utf-8")
    lane = (SRC / "trw_lane.v").read_text(encoding="utf-8")
    out: dict[str, str] = {}

    if variant == "C0":
        return out

    if variant == "C2":
        chip = _sub_once(
            chip,
            "    wire [1:0] slot = tnow[1:0];",
            "    reg [1:0] slot;\n"
            "    always @(posedge clk) begin\n"
            "        if (!rst_n) slot <= 2'd0;\n"
            "        else        slot <= (slot == 2'd2) ? 2'd0 : (slot + 2'd1);\n"
            "    end",
            "C2 slot",
        )
        chip = _sub_once(
            chip,
            ".host_slot (slot == 2'd3),",
            ".host_slot (slot == 2'd2),",
            "C2 host_slot",
        )
        out["trw_chip.v"] = chip
        return out

    if variant == "C4_mod2":
        # Host steal with 4-clock cooldown + mod-2 lanes [L0, L1]
        chip = _sub_once(
            chip,
            "    wire [1:0] slot = tnow[1:0];",
            "    wire [1:0] slot = {1'b0, tnow[0]};\n"
            "    reg  [1:0] h_cool;\n"
            "    wire       host_slot = (h_cool == 2'd0);\n"
            "    wire       h_grant   = h_en;\n"
            "    always @(posedge clk) begin\n"
            "        if (!rst_n)              h_cool <= 2'd0;\n"
            "        else if (h_grant)        h_cool <= 2'd3;\n"
            "        else if (h_cool != 2'd0) h_cool <= h_cool - 2'd1;\n"
            "    end",
            "C4_mod2 slot",
        )
        chip = _sub_once(
            chip,
            ".host_slot (slot == 2'd3),",
            ".host_slot (host_slot),",
            "C4_mod2 host_slot",
        )
        chip = _sub_once(
            chip,
            ".my_slot (slot == k),",
            ".my_slot (!h_grant && (slot == k)),",
            "C4_mod2 my_slot",
        )
        chip = _sub_once(
            chip,
            "        for (j = 0; j < NL; j = j + 1)\n"
            "            if ({30'd0, slot} == j) begin",
            "        if (!h_grant)\n"
            "            for (j = 0; j < NL; j = j + 1)\n"
            "                if ({30'd0, slot} == j) begin",
            "C4_mod2 sram_mux",
        )
        # Non-speculative 1-ahead fetch during EXEC (incl. ex_ld); guard ret!=2 (ENTRY in flight)
        lane = _sub_once(
            lane,
            "    wire   do_fet = mem_go && !acc_v && rb && !st_v && !ex_rt;         // R2",
            "    " + RT_FET_OK_EXPR +
            "    wire   do_fet = mem_go && !acc_v && rb && !st_v && (ret != 2'd2) && rt_fet_ok; // R2+",
            "C4_mod2 do_fet",
        )
        out["trw_chip.v"] = chip
        out["trw_lane.v"] = lane
        return out

    if variant in ("C3", "C4_wc"):
        prefetch = variant == "C4_wc"
        # Lane: expose combinational mem_req (depends only on registered state + eval_en)
        lane = _sub_once(
            lane,
            "    output wire                         mem_en,",
            "    output wire                         mem_req,\n"
            "    output wire                         mem_en,",
            f"{variant} mem_req port",
        )
        fet_cond = "rt_fet_ok" if prefetch else "!ex_rt"
        fet_decl = ("    " + RT_FET_OK_EXPR) if prefetch else ""
        lane = _sub_once(
            lane,
            "    wire   do_fet = mem_go && !acc_v && rb && !st_v && !ex_rt;         // R2",
            fet_decl +
            f"    wire   do_fet = mem_go && !acc_v && rb && !st_v && (ret != 2'd2) && {fet_cond}; // R2\n"
            f"    assign mem_req = eval_en && (acc_v || (rb && !st_v && (ret != 2'd2) && {fet_cond}));",
            f"{variant} do_fet",
        )
        # Chip: work-conserving HOST(cooldown=4) > RR(L0, L1)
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
            f"{variant} arbiter",
        )
        chip = _sub_once(
            chip,
            ".host_slot (slot == 2'd3),",
            ".host_slot (host_slot),",
            f"{variant} host_slot",
        )
        chip = _sub_once(
            chip,
            ".my_slot (slot == k), .mem_rdata (s_rdata), .mem_en (l_en[k]),",
            ".my_slot (!h_grant && (slot == k)), .mem_rdata (s_rdata), .mem_req (l_req[k]), .mem_en (l_en[k]),",
            f"{variant} my_slot",
        )
        chip = _sub_once(
            chip,
            "        for (j = 0; j < NL; j = j + 1)\n"
            "            if ({30'd0, slot} == j) begin",
            "        if (!h_grant)\n"
            "            for (j = 0; j < NL; j = j + 1)\n"
            "                if ({30'd0, slot} == j) begin",
            f"{variant} sram_mux",
        )
        out["trw_chip.v"] = chip
        out["trw_lane.v"] = lane
        return out

    raise ValueError(f"Unknown variant {variant!r}")


def write_patches() -> None:
    PATCH_DIR.mkdir(parents=True, exist_ok=True)
    for variant in VARIANTS:
        if variant == "C0":
            continue
        files = build_variant(variant)
        chunks = []
        for name, new_text in files.items():
            old_text = (SRC / name).read_text(encoding="utf-8")
            diff = difflib.unified_diff(
                old_text.splitlines(keepends=True),
                new_text.splitlines(keepends=True),
                fromfile=f"a/src/{name}",
                tofile=f"b/src/{name}",
            )
            chunks.append("".join(diff))
        (PATCH_DIR / f"{variant}.patch").write_text("".join(chunks), encoding="utf-8", newline="\n")


def emit_variant(variant: str, out_dir: Path) -> None:
    vdir = out_dir / variant
    vdir.mkdir(parents=True, exist_ok=True)
    files = build_variant(variant)
    for name, text in files.items():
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
