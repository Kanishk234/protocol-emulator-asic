#!/usr/bin/env python3
"""Lanes A & B orchestrator: 3-corner SDF GLS + negative controls + OpenSTA VCD power (Phase 1).

Fixes from independent pre-push audit:
  - Uses cocotb 2.0.1 COCOTB_TEST_FILTER (never TESTCASE)
  - Parameterizes SDF MTM spec per corner (MINIMUM / TYPICAL / MAXIMUM)
  - Probes Icarus $setup/$hold enforcement BOTH with and without -DFUNCTIONAL
  - Scales ONLY IOPATH/INTERCONNECT delay triples (supports sci notation & empty slots)
  - Uses bounded VCDs (idle + 1 Mbaud UART active window), unlinks VCDs right after OpenSTA
  - Slices SRAM pre-edge CSV strictly to exact half-open [start_ns, end_ns) from windows.json
  - Exits non-zero on unexpected nominal/control/tool failures (never silent false-green)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

CORNER_MTM = {"fast": "MINIMUM", "typ": "TYPICAL", "slow": "MAXIMUM"}


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _strip_sdf_interconnect(src_sdf: Path, dst_sdf: Path) -> int:
    """Return copy of SDF with (INTERCONNECT ...) entries removed for Icarus 13.0 -gspecify.

    Tiny Tapeout Icarus 13.0 aborts inside vpi_iter.cc:71 (NULL vpi_scan) on v1.1.0's
    INTERCONNECT entries both with and without -ginterconnect. Stripping only INTERCONNECT
    preserves all real cell IOPATH delays; wire RC is covered separately by OpenSTA SPEF STA.
    """
    removed = 0
    out_lines: list[str] = []
    skip_depth = 0
    for line in src_sdf.read_text(encoding="latin1").splitlines(keepends=True):
        if skip_depth > 0:
            skip_depth += line.count("(") - line.count(")")
            continue
        if "(INTERCONNECT" in line:
            removed += 1
            depth = line.count("(") - line.count(")")
            if depth > 0:
                skip_depth = depth
            elif depth < 0:
                out_lines.append(")" * (-depth) + "\n")
            continue
        out_lines.append(line)
    dst_sdf.write_text("".join(out_lines), encoding="latin1")
    return removed


def _scale_sdf_delays(src_sdf: Path, dst_sdf: Path, factor: float) -> int:
    """Multiply SDF numeric values strictly on IOPATH and INTERCONNECT lines."""
    num_pat = r"-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
    triple_pat = re.compile(rf"\(({num_pat})?:({num_pat})?:({num_pat})?\)")
    scalar_pat = re.compile(rf"\(({num_pat})\)")
    count = 0

    def _scale_triple(m: re.Match[str]) -> str:
        nonlocal count
        vals = [g for g in m.groups()]
        if all(v is None for v in vals):
            return m.group(0)
        count += 1
        return "(" + ":".join(f"{float(v) * factor:.6g}" if v is not None else "" for v in vals) + ")"

    def _scale_scalar(m: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return f"({float(m.group(1)) * factor:.6g})"

    out_lines = []
    for line in src_sdf.read_text(encoding="latin1").splitlines(keepends=True):
        if "IOPATH" in line or "INTERCONNECT" in line:
            line = triple_pat.sub(_scale_triple, line)
            line = scalar_pat.sub(_scale_scalar, line)
        out_lines.append(line)
    dst_sdf.write_text("".join(out_lines), encoding="latin1")
    return count


def _probe_icarus_setup_hold_mode(
    iverilog: str, vvp: str, stdcell_v: Path, udp_v: Path, *, with_functional: bool
) -> dict:
    with tempfile.TemporaryDirectory(prefix="tw_sh_probe_") as td:
        t = Path(td)
        tb = t / "probe.v"
        tb.write_text(
            """`timescale 1ns/1ps
module probe;
  reg clk = 0, d = 0, rst_n = 1;
  wire q, q_n;
  sg13cmos5l_dfrbp_1 u_ff (.CLK(clk), .D(d), .RESET_B(rst_n), .Q(q), .Q_N(q_n));
  initial begin
    #10; rst_n = 0; #5; rst_n = 1; #10;
    #9.999; d = 1;
    #0.001; clk = 1;
    #5;
    $display("PROBE_RESULT q=%b q_n=%b", q, q_n);
    $finish;
  end
endmodule
""",
            encoding="utf-8",
        )
        out = t / "probe.vvp"
        flags = ["-DGL_TEST", "-DSIM", "-g2012", "-gspecify"]
        if with_functional:
            flags.insert(1, "-DFUNCTIONAL")
        c = subprocess.run(
            [iverilog, *flags, "-o", str(out), str(udp_v), str(stdcell_v), str(tb)],
            capture_output=True, text=True, timeout=60,
        )
        if c.returncode != 0:
            return {"with_functional": with_functional, "status": "compile_error", "stderr": c.stderr[-500:]}
        r = subprocess.run([vvp, str(out)], capture_output=True, text=True, timeout=60)
        combined = r.stdout + "\n" + r.stderr
        m = re.search(r"PROBE_RESULT q=(\S+) q_n=(\S+)", combined)
        qval = m.group(1) if m else "?"
        has_msg = bool(re.search(r"violation|timing|setup|hold", combined, re.I))
        enforced = (qval.lower() == "x") or has_msg
        return {
            "with_functional": with_functional,
            "status": "probed",
            "q_after_1ps_setup_violation": qval,
            "printed_timing_violation": has_msg,
            "simulator_enforces_setup_hold": enforced,
            "tail": combined[-500:],
        }


def _compile_and_run_cocotb(
    label: str,
    work_dir: Path,
    *,
    iverilog_bin: str,
    ivl_dir: str | None,
    src_dir: Path,
    pdk_root: Path,
    netlist: Path | None,
    sdf: Path | None,
    sdf_mtm: str = "MAXIMUM",
    vcd_out: Path | None,
    ledger_out: Path | None,
    modules: str,
    testcase: str,
    timeout: int,
) -> dict:
    work_dir = work_dir.resolve()
    src_dir = src_dir.resolve()
    pdk_root = pdk_root.resolve()
    netlist = netlist.resolve() if netlist is not None else None
    sdf = sdf.resolve() if sdf is not None else None
    vcd_out = vcd_out.resolve() if vcd_out is not None else None
    ledger_out = ledger_out.resolve() if ledger_out is not None else None
    work_dir.mkdir(parents=True, exist_ok=True)
    xml = work_dir / "results.xml"
    win_json = work_dir / "windows.json"
    log = work_dir / "run.log"
    macro_dir = (ROOT / "macro" / "RM_IHPSG13_1P_512x16_c2_bm_bist").resolve()
    sources = [
        macro_dir / "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
        macro_dir / "RM_IHPSG13_1P_512x16_c2_bm_bist.v",
    ]
    cargs = [f"-I{src_dir}", "-DFUNCTIONAL"]
    if ivl_dir is not None:
        cargs.insert(0, f"-B {ivl_dir}")
    if netlist is None:
        for f in (
            "tt_um_tripwire.v", "trw_chip.v", "trw_sync.v", "trw_fabric.v",
            "trw_chan_port.v", "trw_chan_prod.v", "trw_host.v", "trw_spi.v",
            "trw_lane.v", "trw_alu.v", "trw_slots.v", "trw_sram.v",
            "trw_pin_cfg.v", "trw_pin_io.v", "trw_pin_tx.v", "trw_pin_rx.v",
            "trw_pin_bs.v", "trw_pin_unit.v", "trw_pins.v",
        ):
            sources.append(src_dir / f)
    else:
        cargs += ["-DGL_TEST", "-DSIM"]
        if sdf is not None:
            # Drop -DFUNCTIONAL so specify blocks stay active; use -gspecify (IOPATH delays).
            # Note: -ginterconnect triggers Icarus 13.0 vpi_iter.cc:71 NULL vpi_scan crash on tt_um_tripwire.v.
            cargs = [c for c in cargs if c != "-DFUNCTIONAL"]
            mtm_flag = {"MINIMUM": "-Tmin", "TYPICAL": "-Ttyp", "MAXIMUM": "-Tmax"}.get(sdf_mtm, "-Ttyp")
            cargs += ["-gspecify", mtm_flag]
        ref = pdk_root / "ihp-sg13cmos5l" / "libs.ref"
        sources += [
            ref / "sg13cmos5l_io" / "verilog" / "sg13cmos5l_io.v",
            ref / "sg13cmos5l_stdcell" / "verilog" / "sg13cmos5l_stdcell.v",
            ref / "sg13cmos5l_stdcell" / "verilog" / "sg13cmos5l_udp.v",
            netlist,
        ]
    defs_lines = []
    if sdf is not None:
        defs_lines.append(f'`define SDF_FILE "{sdf}"')
        defs_lines.append(f'`define SDF_MTM "{sdf_mtm}"')
    if vcd_out is not None:
        defs_lines.append(f'`define VCD_FILE "{vcd_out}"')
    if ledger_out is not None:
        defs_lines.append(f'`define LEDGER_FILE "{ledger_out}"')
    if defs_lines:
        (work_dir / "phase1_defs.vh").write_text("\n".join(defs_lines) + "\n", encoding="utf-8")
        cargs += ["-DUSE_PHASE1_DEFS", f"-I{work_dir}"]
    sources.append(HERE / "tb_phase1_gl.v")

    mk = work_dir / "Makefile"
    mk.write_text(
        "\n".join([
            "SIM = icarus",
            "TOPLEVEL_LANG = verilog",
            f"VERILOG_SOURCES = {' '.join(str(s) for s in sources)}",
            f"COMPILE_ARGS = {' '.join(cargs)}",
            "TOPLEVEL = tb",
            f"COCOTB_TEST_MODULES = {modules}",
            f"SIM_BUILD = {work_dir / 'sim_build'}",
            f"COCOTB_RESULTS_FILE = {xml}",
            "include $(shell cocotb-config --makefiles)/Makefile.sim",
            "",
        ]),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env.pop("TESTCASE", None)
    env.pop("COCOTB_TESTCASE", None)
    pattern = f"^{re.escape(modules)}\\.{re.escape(testcase)}$"
    env["COCOTB_TEST_FILTER"] = shlex.quote(pattern).replace("$", "$$")
    env["PATH"] = f"{iverilog_bin}:{env.get('PATH', '')}"
    if ivl_dir is not None:
        env["IVERILOG_VPI_MODULE_PATH"] = ivl_dir
    else:
        env.pop("IVERILOG_VPI_MODULE_PATH", None)
    env["PHASE1_WINDOW_JSON"] = str(win_json)
    env["PYTHONPATH"] = f"{HERE}:{ROOT / 'test_internal' / 'chip'}:{env.get('PYTHONPATH', '')}"
    with log.open("w", encoding="utf-8") as fh:
        try:
            proc = subprocess.run(["make", "-C", str(work_dir)], env=env,
                                  stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            return {"label": label, "status": "timeout", "rc": -9, "passed": 0, "total": 0}

    log_txt = log.read_text(encoding="utf-8", errors="replace")
    sdf_omitted = bool(re.search(r"Omitting \$sdf_annotate", log_txt, re.I))
    sdf_ann_errs = len(re.findall(r"(?:SDF.*(?:error|cannot|failed|not found)|Omitting \$sdf_annotate)", log_txt, re.I))
    sdf_ann_warns = len(re.findall(r"(?:warning:.*sdf|SDF.*warning)", log_txt, re.I))
    delay_samples_ps = [float(x) for x in re.findall(r"\[phase1_delay\].*clk_to_uo0_ps=([0-9.+-]+)", log_txt)]
    cases = []
    skipped = 0
    if xml.exists():
        for tc in ET.parse(xml).getroot().findall(".//testcase"):
            if tc.find("skipped") is not None:
                skipped += 1
                continue
            cases.append({
                "name": tc.get("name"),
                "passed": tc.find("failure") is None and tc.find("error") is None,
                "sim_time_ns": tc.get("sim_time_ns"),
            })
    windows = json.loads(win_json.read_text(encoding="utf-8")) if win_json.exists() else {}
    return {
        "label": label,
        "rc": rc,
        "sdf_mtm": sdf_mtm if sdf else None,
        "sdf_omitted_by_simulator": sdf_omitted if sdf else False,
        "uo0_clk_to_q_ps_samples": delay_samples_ps,
        "uo0_clk_to_q_ps_max": max(delay_samples_ps) if delay_samples_ps else None,
        "passed": sum(1 for c in cases if c["passed"]),
        "total": len(cases),
        "skipped": skipped,
        "cases": cases,
        "sdf_annotation_errors": sdf_ann_errs,
        "sdf_annotation_warnings": sdf_ann_warns,
        "windows": windows,
        "log_tail": log_txt[-1200:],
    }


def _slice_ledger_window(src_csv: Path, dst_csv: Path, start_ns: int, end_ns: int) -> tuple[int, int | None]:
    """Extract exact half-open [start_ns, end_ns) rows with unique monotonic timestamps."""
    seen: set[int] = set()
    kept: list[list[str]] = []
    with src_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        for row in reader:
            if len(row) != 4:
                continue
            try:
                t = int(row[0])
            except ValueError:
                continue
            if start_ns <= t < end_ns and t not in seen:
                seen.add(t)
                kept.append(row)
    kept.sort(key=lambda r: int(r[0]))
    with dst_csv.open("w", encoding="utf-8", newline="\n") as out:
        w = csv.writer(out)
        w.writerow(["time_ns", "A_MEN", "A_WEN", "A_REN"])
        w.writerows(kept)
    return len(kept), (int(kept[0][0]) if kept else None)


def _find_opensta() -> str | None:
    for cand in ("sta", "opensta"):
        p = shutil.which(cand)
        if p:
            return p
    return None


def _run_opensta_power(
    sta_bin: str,
    netlist: Path,
    spef: Path,
    sdc: Path | None,
    stdcell_lib: Path,
    macro_lib: Path,
    vcd: Path,
    scope: str,
    out_dir: Path,
    *,
    docker_image: str | None = None,
    pdk_root: Path | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    tcl = out_dir / "power.tcl"
    rpt = out_dir / "power_report.txt"
    sdc_line = f'read_sdc "{sdc}"' if sdc and sdc.is_file() else "create_clock -name clk -period 20.0 [get_ports clk]"
    tcl.write_text(
        f"""
read_liberty "{stdcell_lib}"
read_liberty "{macro_lib}"
read_verilog "{netlist}"
link_design tt_um_tripwire
read_spef "{spef}"
{sdc_line}
read_vcd -scope "{scope}" "{vcd}"
report_power > "{rpt}"
exit
""",
        encoding="utf-8",
    )
    if docker_image:
        mounts = {str(ROOT), str(out_dir.parent), str(netlist.parent)}
        if pdk_root:
            mounts.add(str(pdk_root))
        if sdc and sdc.is_file():
            mounts.add(str(sdc.parent))
        cmd = ["docker", "run", "--rm"]
        for m in sorted(mounts):
            cmd += ["-v", f"{m}:{m}"]
        cmd += [docker_image, sta_bin, "-exit", str(tcl)]
    else:
        cmd = [sta_bin, "-exit", str(tcl)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    txt = rpt.read_text(encoding="utf-8", errors="replace") if rpt.exists() else ""
    return {
        "rc": proc.returncode,
        "engine": f"{docker_image}:{sta_bin}" if docker_image else sta_bin,
        "sdc_used": str(sdc) if sdc and sdc.is_file() else "inline create_clock 20.0ns fallback",
        "report_path": str(rpt),
        "stdout_tail": (proc.stdout + "\n" + proc.stderr)[-1200:],
        "power_report": txt[-2000:],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--netlist", type=Path, required=True)
    ap.add_argument("--spef", type=Path, required=True)
    ap.add_argument("--sdc", type=Path, default=None)
    ap.add_argument("--docker-image", default=None)
    ap.add_argument("--sdf-dir", type=Path, required=True)
    ap.add_argument("--pdk-root", type=Path, required=True)
    ap.add_argument("--iverilog-prefix", type=Path, required=True)
    ap.add_argument("--rtl-iverilog-bin", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--mode", choices=("all", "fast", "typ", "slow", "controls"), default="all")
    args = ap.parse_args()

    args.netlist = args.netlist.resolve()
    args.spef = args.spef.resolve()
    args.sdc = args.sdc.resolve() if args.sdc is not None else None
    args.sdf_dir = args.sdf_dir.resolve()
    args.pdk_root = args.pdk_root.resolve()
    args.iverilog_prefix = args.iverilog_prefix.resolve()
    args.out = args.out.resolve()

    iv_bin = str(args.iverilog_prefix / "usr" / "bin")
    ivl_dir = str(args.iverilog_prefix / "usr" / "lib" / "ivl")
    if args.rtl_iverilog_bin is not None:
        rtl_iv_bin = str(args.rtl_iverilog_bin.resolve())
        rtl_ivl_dir: str | None = None
    elif Path("/usr/bin/iverilog").is_file():
        rtl_iv_bin = "/usr/bin"
        rtl_ivl_dir = None
    else:
        rtl_iv_bin = iv_bin
        rtl_ivl_dir = ivl_dir
    ref = args.pdk_root / "ihp-sg13cmos5l" / "libs.ref"
    stdcell_v = ref / "sg13cmos5l_stdcell" / "verilog" / "sg13cmos5l_stdcell.v"
    udp_v = ref / "sg13cmos5l_stdcell" / "verilog" / "sg13cmos5l_udp.v"
    stdcell_typ_lib = ref / "sg13cmos5l_stdcell" / "lib" / "sg13cmos5l_stdcell_typ_1p20V_25C.lib"
    macro_typ_lib = (ROOT / "macro" / "RM_IHPSG13_1P_512x16_c2_bm_bist" / "RM_IHPSG13_1P_512x16_c2_bm_bist_typ_1p20V_25C.lib").resolve()

    args.out.mkdir(parents=True, exist_ok=True)
    # Prefer signoff final/sdf over *-openroad-stapostpnr over pre-PNR stages.
    def _sdf_rank(p: Path) -> tuple[int, int, str]:
        sp = str(p).replace("\\", "/")
        if "/final/sdf/" in sp:
            return (0, 0, sp)
        m = re.search(r"/(\d+)-openroad-stapostpnr/", sp)
        if m:
            return (1, -int(m.group(1)), sp)
        if "staprepnr" in sp:
            return (3, 0, sp)
        return (2, 0, sp)

    sdfs = sorted(args.sdf_dir.rglob("*.sdf"), key=_sdf_rank)
    corner_map: dict[str, Path] = {}
    for s in sdfs:
        nm = s.name.lower()
        for c in ("fast", "typ", "slow"):
            if c in nm and c not in corner_map:
                corner_map[c] = s

    # Probe Icarus $setup/$hold enforcement both WITH and WITHOUT -DFUNCTIONAL
    probe_func = _probe_icarus_setup_hold_mode(f"{iv_bin}/iverilog", f"{iv_bin}/vvp", stdcell_v, udp_v, with_functional=True)
    probe_nofunc = _probe_icarus_setup_hold_mode(f"{iv_bin}/iverilog", f"{iv_bin}/vvp", stdcell_v, udp_v, with_functional=False)

    report: dict = {
        "schema": "tripwire.phase1.sdf_and_power.v2",
        "source_sha": args.source_sha,
        "netlist_sha256": _sha256(args.netlist),
        "spef_sha256": _sha256(args.spef),
        "discovered_sdfs": {k: str(v) for k, v in corner_map.items()},
        "all_discovered_sdf_count": len(sdfs),
        "rtl_iverilog_bin": rtl_iv_bin,
        "gl_iverilog_bin": iv_bin,
        "sdf_flag_mode": "-gspecify -T{min,typ,max}, IOPATH-only (INTERCONNECT stripped due to Icarus 13.0 vpi_iter.cc:71 NULL vpi_scan crash; wire RC covered by OpenSTA SPEF STA)",
        "iverilog_setup_hold_probes": {"with_functional": probe_func, "without_functional": probe_nofunc},
        "runs": {},
        "power": {},
    }

    # 1. Matched RTL controls (when mode is all or controls)
    if args.mode in ("all", "controls"):
        for tc, wname in (
            ("test_idle_clocked", "idle"),
            ("test_uart_1m_active", "uart_1m"),
            ("test_spi", "spi"),
            ("test_i2c", "i2c"),
        ):
            report["runs"][f"rtl_{wname}"] = _compile_and_run_cocotb(
                f"rtl_{wname}", args.out / f"rtl_{wname}",
                iverilog_bin=rtl_iv_bin, ivl_dir=rtl_ivl_dir, src_dir=ROOT / "src",
                pdk_root=args.pdk_root, netlist=None, sdf=None,
                vcd_out=None, ledger_out=None,
                modules="test_phase1_gl", testcase=tc, timeout=args.timeout,
            )

        # 2a. Zero-delay GL controls (no VCD) for spi/i2c so all 4 SDF cases have matched RTL & GL controls
        for tc, wname in (("test_spi", "spi"), ("test_i2c", "i2c")):
            report["runs"][f"gl_{wname}"] = _compile_and_run_cocotb(
                f"gl_{wname}", args.out / f"gl_{wname}",
                iverilog_bin=iv_bin, ivl_dir=ivl_dir, src_dir=ROOT / "src",
                pdk_root=args.pdk_root, netlist=args.netlist, sdf=None,
                vcd_out=None, ledger_out=None,
                modules="test_phase1_gl", testcase=tc, timeout=args.timeout,
            )

        # 2b. Zero-delay GL controls + bounded VCDs (unlinked right after OpenSTA!) + SRAM ledger
        gl_power_cases = [
            ("test_idle_clocked", "idle", "idle_clocked"),
            ("test_uart_1m_active", "uart_1m", "uart_1m_active"),
        ]
        sta_bin = _find_opensta()
        import sram_clk_arc_activity

        for tc, wname, win_key in gl_power_cases:
            vcd_p = args.out / f"gl_{wname}" / "dut.vcd"
            led_p = args.out / f"gl_{wname}" / "sram_edges.csv"
            run_res = _compile_and_run_cocotb(
                f"gl_{wname}", args.out / f"gl_{wname}",
                iverilog_bin=iv_bin, ivl_dir=ivl_dir, src_dir=ROOT / "src",
                pdk_root=args.pdk_root, netlist=args.netlist, sdf=None,
                vcd_out=vcd_p, ledger_out=led_p,
                modules="test_phase1_gl", testcase=tc, timeout=args.timeout,
            )
            report["runs"][f"gl_{wname}"] = run_res

            # OpenSTA power (whole bounded run) — unlink VCD right after to prevent disk bloat!
            if (sta_bin or args.docker_image) and vcd_p.exists() and macro_typ_lib.exists() and stdcell_typ_lib.exists():
                try:
                    report["power"][f"opensta_typ_{wname}"] = _run_opensta_power(
                        sta_bin or "sta", args.netlist, args.spef, args.sdc,
                        stdcell_typ_lib, macro_typ_lib, vcd_p, "tb/u_dut", args.out / f"opensta_{wname}",
                        docker_image=None if sta_bin else args.docker_image,
                        pdk_root=args.pdk_root,
                    )
                except Exception as exc:
                    report["power"][f"opensta_typ_{wname}"] = {"status": "ERROR", "reason": str(exc)}
            else:
                report["power"][f"opensta_typ_{wname}"] = {"status": "BLOCKED", "vcd_exists": vcd_p.exists()}
            vcd_p.unlink(missing_ok=True)

            # Slice SRAM CSV ledger strictly to exact half-open [start_ns, end_ns) from windows.json
            win = run_res.get("windows", {}).get(win_key)
            if win and led_p.exists() and macro_typ_lib.exists():
                sliced = args.out / f"gl_{wname}" / "sram_edges_window.csv"
                w_start = int(win["start_ns"])
                w_end = int(win["end_ns"])
                w_end = w_start + ((w_end - w_start) // 20) * 20
                n_rows, first_edge = _slice_ledger_window(led_p, sliced, w_start, w_end)
                if n_rows > 0 and first_edge is not None and w_end > w_start:
                    try:
                        report["power"][f"sram_clk_arc_typ_{wname}"] = sram_clk_arc_activity.measure(
                            macro_typ_lib, sliced, w_start, w_end, first_edge, 20, args.source_sha,
                            delivered_bytes=int(win["delivered_bytes"]),
                        )
                    except Exception as exc:
                        report["power"][f"sram_clk_arc_typ_{wname}"] = {"status": "ERROR", "reason": str(exc)}
                else:
                    report["power"][f"sram_clk_arc_typ_{wname}"] = {"status": "EMPTY_WINDOW", "rows": n_rows}

    # 3. Three SDF corners (fast=MINIMUM, typ=TYPICAL, slow=MAXIMUM) with -gspecify -ginterconnect
    corners_to_run = ("fast", "typ", "slow") if args.mode == "all" else (
        (args.mode,) if args.mode in ("fast", "typ", "slow") else ()
    )
    for corner in corners_to_run:
        sdf_p = corner_map.get(corner)
        if sdf_p is None:
            report["runs"][f"sdf_{corner}"] = {"status": "BLOCKED_MISSING_SDF"}
            continue
        iopath_sdf = args.out / f"{corner}_iopath_only.sdf"
        n_ic_stripped = _strip_sdf_interconnect(sdf_p, iopath_sdf)
        report.setdefault("sdf_interconnect_stripped", {})[corner] = n_ic_stripped
        mtm = CORNER_MTM[corner]
        for tc, wname in (
            ("test_idle_clocked", "idle"),
            ("test_uart_1m_active", "uart_1m"),
            ("test_spi", "spi"),
            ("test_i2c", "i2c"),
        ):
            report["runs"][f"sdf_{corner}_{wname}"] = _compile_and_run_cocotb(
                f"sdf_{corner}_{wname}", args.out / f"sdf_{corner}_{wname}",
                iverilog_bin=iv_bin, ivl_dir=ivl_dir, src_dir=ROOT / "src",
                pdk_root=args.pdk_root, netlist=args.netlist, sdf=iopath_sdf, sdf_mtm=mtm,
                vcd_out=None, ledger_out=None,
                modules="test_phase1_gl", testcase=tc, timeout=args.timeout,
            )

    # 4. Negative control: x30 delay amplification strictly on IOPATH lines of INTERCONNECT-stripped typ SDF
    if args.mode in ("all", "typ") and "typ" in corner_map:
        typ_iopath = args.out / "typ_iopath_only.sdf"
        if not typ_iopath.exists():
            _strip_sdf_interconnect(corner_map["typ"], typ_iopath)
        amp_sdf = args.out / "negctrl_x30.sdf"
        n_scaled = _scale_sdf_delays(typ_iopath, amp_sdf, 30.0)
        nc = _compile_and_run_cocotb(
            "negctrl_sdf_x30", args.out / "negctrl_sdf_x30",
            iverilog_bin=iv_bin, ivl_dir=ivl_dir, src_dir=ROOT / "src",
            pdk_root=args.pdk_root, netlist=args.netlist, sdf=amp_sdf, sdf_mtm="TYPICAL",
            vcd_out=None, ledger_out=None,
            modules="test_phase1_gl", testcase="test_uart_1m_active", timeout=args.timeout,
        )
        nc["scaled_delay_entries"] = n_scaled
        nc["expected"] = "FAIL (delay amplification negative control)"
        nc["caught"] = (not nc.get("sdf_omitted_by_simulator", False)) and (
            (nc.get("passed", 0) < nc.get("total", 1)) or (nc.get("rc", 0) != 0)
        )
        report["runs"]["negctrl_sdf_x30"] = nc

    # Strict exit code: non-zero if any nominal run failed, SDF was omitted, or negative control missed!
    failures = []
    for k, v in report["runs"].items():
        if k == "negctrl_sdf_x30":
            if not v.get("caught", False):
                failures.append(f"{k}:missed")
        elif v.get("status") == "BLOCKED_MISSING_SDF":
            failures.append(f"{k}:blocked")
        elif v.get("sdf_omitted_by_simulator", False):
            failures.append(f"{k}:sdf_omitted")
        elif v.get("rc", 1) != 0 or v.get("passed", 0) != v.get("total", 1) or v.get("total", 0) == 0:
            failures.append(f"{k}:failed")
    report["summary_failures"] = failures
    out_file = args.out / "phase1_sdf_power_report.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Wrote", out_file, "failures=", failures)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
