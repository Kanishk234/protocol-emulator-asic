#!/usr/bin/env python3
"""Lane D partitioned RTL-to-routed-netlist equivalence check (Phase 1).

Fixes from independent pre-push audit:
  - Uses `read_liberty -lib` (NOT `sg13cmos5l_udp.v` which Yosys cannot parse!)
  - Ties uo_out[3] (MISO) driver to 1'b0 for the negative control (never floating under -undef!)
  - Runs bounded `equiv_simple` + `equiv_induct -seq 1` (with explicit timeout & honest status)
  - Exits non-zero if tool unavailable, negative control missed, or equiv failed/timed out
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_yosys_equiv(
    src_dir: Path,
    netlist_path: Path,
    stdcell_lib: Path,
    out_json: Path,
    *,
    timeout: int = 300,
    docker_image: str | None = None,
) -> dict:
    src_dir = src_dir.resolve()
    netlist_path = netlist_path.resolve()
    stdcell_lib = stdcell_lib.resolve()
    out_json = out_json.resolve()
    rtl_files = [
        src_dir / f for f in (
            "tt_um_tripwire.v", "trw_chip.v", "trw_sync.v", "trw_fabric.v",
            "trw_chan_port.v", "trw_chan_prod.v", "trw_host.v", "trw_spi.v",
            "trw_lane.v", "trw_alu.v", "trw_slots.v", "trw_sram.v",
            "trw_pin_cfg.v", "trw_pin_io.v", "trw_pin_tx.v", "trw_pin_rx.v",
            "trw_pin_bs.v", "trw_pin_unit.v", "trw_pins.v",
        )
    ]
    macro_bb = """
(* blackbox *)
module RM_IHPSG13_1P_512x16_c2_bm_bist (
    input A_CLK, input A_MEN, input A_WEN, input A_REN,
    input [8:0] A_ADDR, input [15:0] A_DIN, input A_DLY,
    output [15:0] A_DOUT, input [15:0] A_BM,
    input A_BIST_CLK, input A_BIST_EN, input A_BIST_MEN,
    input A_BIST_WEN, input A_BIST_REN, input [8:0] A_BIST_ADDR,
    input [15:0] A_BIST_DIN, input [15:0] A_BIST_BM
);
endmodule
(* blackbox *)
module sg13cmos5l_lgcp_1 (input CLK, input GATE, output GCLK);
endmodule
"""

    def _run_one(label: str, gate_nl: Path, expect_equiv: bool) -> dict:
        gate_nl = gate_nl.resolve()
        with tempfile.TemporaryDirectory(prefix=f"tw_eq_{label}_") as td:
            t = Path(td).resolve()
            bb = t / "bb.v"
            bb.write_text(macro_bb, encoding="utf-8")
            ys = t / "run.ys"
            rtl_reads = " ".join(f'"{p}"' for p in rtl_files)
            # Load Liberty *without* -lib so cell functional equations/FFs are imported
            # and flattened into primitives; SRAM macro & ICG stay blackboxed.
            ys.write_text(
                f"""
read_verilog -sv "{bb}"
read_verilog -I"{src_dir}" {rtl_reads}
prep -top tt_um_tripwire -flatten
async2sync
design -stash gold

read_liberty -ignore_miss_func -ignore_miss_dir -nooverwrite "{stdcell_lib}"
read_verilog -sv "{bb}"
read_verilog "{gate_nl}"
hierarchy -check -top tt_um_tripwire
proc
flatten
setattr -mod -set blackbox 1 RM_IHPSG13_1P_512x16_c2_bm_bist sg13cmos5l_lgcp_1
opt_clean -purge
prep -top tt_um_tripwire
async2sync
design -stash gate

design -copy-from gold -as gold tt_um_tripwire
design -copy-from gate -as gate tt_um_tripwire
read_verilog -sv "{bb}"
setattr -mod -set blackbox 1 RM_IHPSG13_1P_512x16_c2_bm_bist sg13cmos5l_lgcp_1
equiv_make gold gate equiv
prep -top equiv
async2sync
cutpoint t:RM_IHPSG13_1P_512x16_c2_bm_bist t:sg13cmos5l_lgcp_1
delete t:RM_IHPSG13_1P_512x16_c2_bm_bist t:sg13cmos5l_lgcp_1
equiv_simple -undef
equiv_induct -undef -seq 1
equiv_status -assert
""",
                encoding="utf-8",
            )
            if docker_image:
                mounts = {str(src_dir), str(gate_nl.parent), str(stdcell_lib.parent), str(t)}
                cmd = ["docker", "run", "--rm"]
                for m in sorted(mounts):
                    cmd += ["-v", f"{m}:{m}"]
                cmd += [docker_image, "yosys", "-q", "-s", str(ys)]
            else:
                cmd = ["yosys", "-q", "-s", str(ys)]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
                rc = proc.returncode
                tail = (proc.stdout + "\n" + proc.stderr)[-2500:]
                unproven_hit = bool(re.search(r"Found \d+ unproven|unproven \$equiv|EQUIV.*FAIL", tail, re.I))
                if expect_equiv:
                    status = "PROVED_EQUIV" if rc == 0 else "UNPROVED_OR_FAILED"
                else:
                    if rc != 0 and unproven_hit:
                        status = "NEGCTRL_CAUGHT"
                    elif rc == 0:
                        status = "NEGCTRL_MISSED"
                    else:
                        status = "NEGCTRL_TOOL_OR_SCRIPT_ERROR"
            except subprocess.TimeoutExpired:
                rc = -9
                tail = f"timeout after {timeout}s"
                status = "TIMEOUT"
            except FileNotFoundError as exc:
                rc = -1
                tail = str(exc)
                status = "TOOL_UNAVAILABLE"
            return {
                "label": label,
                "engine": f"{docker_image}:yosys" if docker_image else "yosys",
                "expect_equiv": expect_equiv,
                "returncode": rc,
                "status": status,
                "tail": tail,
            }

    # 1. Exact v1.1.0 RTL vs routed netlist (SRAM macro & ICG blackboxed)
    nominal = _run_one("v110_rtl_vs_routed", netlist_path, expect_equiv=True)

    # 2. Negative control: tie uo_out[3] (MISO) buffer output to 1'b0 via assign override (non-floating!)
    negctrl = {"label": "negctrl_miso_tied0", "status": "NOT_RUN", "reason": "anchor missing"}
    nl_txt = netlist_path.read_text(encoding="utf-8", errors="replace")
    with tempfile.TemporaryDirectory(prefix="tw_eq_neg_") as td:
        mut_nl = Path(td) / "mut_nl.v"
        replaced, n = re.subn(
            r"(\.(?:X|Q|Y)\s*\(\s*)(uo_out\[3\])(\s*\))",
            r"\1_mut_orig_miso\3",
            nl_txt,
            count=1,
        )
        if n > 0:
            replaced = re.sub(
                r"(module\s+tt_um_tripwire\s*\([^;]*;)",
                r"\1\n wire _mut_orig_miso;\n assign uo_out[3] = 1'b0;",
                replaced,
                count=1,
                flags=re.S,
            )
            mut_nl.write_text(replaced, encoding="utf-8")
            negctrl = _run_one("negctrl_miso_tied0", mut_nl, expect_equiv=False)
            negctrl["mutation_applied"] = True
        else:
            negctrl["mutation_applied"] = False

    report = {
        "schema": "tripwire.phase1.lane_d_equiv.v2",
        "scope": "flattened RTL vs routed netlist via read_liberty (SRAM macro & sg13cmos5l_lgcp_1 ICG blackboxed)",
        "caveat": "Does NOT prove internal SRAM array equivalence, analog/latch timing transparency, or silicon behavior. Unproved/timeout means inconclusive, NOT proven equivalent.",
        "netlist_sha256": _sha256(netlist_path),
        "stdcell_lib_sha256": _sha256(stdcell_lib),
        "results": [nominal, negctrl],
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, default=ROOT / "src")
    ap.add_argument("--netlist", type=Path, required=True)
    ap.add_argument("--stdcell-lib", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--docker-image", default=None)
    args = ap.parse_args()
    rep = run_yosys_equiv(
        args.src, args.netlist, args.stdcell_lib, args.out,
        timeout=args.timeout, docker_image=args.docker_image,
    )
    ok = (
        rep["results"][0]["status"] == "PROVED_EQUIV"
        and rep["results"][1]["status"] == "NEGCTRL_CAUGHT"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
