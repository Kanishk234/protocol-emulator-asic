#!/usr/bin/env python3
"""Estimate the released chip's power while one workload runs. An estimate from tools, not a silicon measurement.

  python run_power.py --netlist N --spef S --pdk-root P --icarus I --sta STA --out DIR [--delays LIST] [--keep] WORKLOAD ...

For each workload of test_power.py: simulate the routed gates in Icarus, record every net, then let OpenSTA work out
the power of the quiet window and of the active window. --delays adds the layout's delays (a list made by
test_internal/gl_timing/sdf_to_list.py), so glitches count too.

The SRAM's share is worked out twice. OpenSTA multiplies the average of each SRAM pin, as if the pins were
independent, but on this chip WEN and REN are opposites and a write needs MEN. So this script also counts the state of
the pins at every clock and adds up the library's energies itself ("sram_exact").
"""
import argparse
import csv
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MACRO = ROOT / "macro/RM_IHPSG13_1P_512x16_c2_bm_bist"
CORNERS = {"typ": ("typ_1p20V_25C", "typ_1p20V_25C"), "slow": ("slow_1p08V_125C", "slow_1p08V_125C"),
           "fast": ("fast_1p32V_m40C", "fast_1p32V_m55C")}
GROUPS = ("Sequential", "Combinational", "Clock", "Macro", "Total")
CLOCK_PS = 20_000


def compile_bench(a, out):
    cells = a.pdk_root / "ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog"
    command = [a.icarus / "usr/bin/iverilog", "-B", a.icarus / "usr/lib/ivl", "-g2012", "-s", "tb_chip", "-o", out / "bench.vvp"]
    sources = [HERE / "tb_power.v", a.netlist, cells / "sg13cmos5l_udp.v", cells / "sg13cmos5l_stdcell.v", *sorted(MACRO.glob("*.v"))]
    if a.delays:
        subprocess.run(["gcc", "-O2", "-shared", "-fPIC", f"-I{a.icarus}/usr/include/iverilog", "-o", out / "path_delays.vpi",
                        ROOT / "test_internal/gl_timing/path_delays.c"], check=True)
        command += ["-gspecify", "-DTB=tb_chip", "-s", "delays", f"-L{out}", "-mpath_delays"]
        sources.append(ROOT / "test_internal/gl_timing/tb_timing.v")
    else:
        command += ["-DFUNCTIONAL", "-DGL_TEST", "-DSIM"]
    with (out / "compile.log").open("w") as log:
        subprocess.run([str(c) for c in command + sources], check=True, stdout=log, stderr=log)


def simulate(a, out, name):
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    for old in ("results.xml", "windows.json"):
        (folder / old).unlink(missing_ok=True)
    config = lambda *x: subprocess.run([sys.executable, "-m", "cocotb_tools.config", *x], check=True, capture_output=True, text=True).stdout.strip()
    env = dict(os.environ, PYTHONPATH=str(HERE), COCOTB_TEST_MODULES="test_power", COCOTB_TEST_FILTER=rf"{name}$",
               COCOTB_TOPLEVEL="tb_chip", TOPLEVEL_LANG="verilog", COCOTB_RESULTS_FILE=str(folder / "results.xml"),
               PYGPI_PYTHON_BIN=sys.executable, LIBPYTHON_LOC=config("--libpython"), GATES="yes", POWER_WINDOWS=str(folder / "windows.json"))
    command = [a.icarus / "usr/bin/vvp", "-M", a.icarus / "usr/lib/ivl", "-M", out, "-M", config("--lib-dir"),
               "-m", config("--lib-name", "vpi", "icarus"), out / "bench.vvp", f"+vcd={folder}/chip.vcd", f"+sram={folder}/sram.csv"]
    if a.delays:
        command.append(f"+delays={a.delays}")
    with (folder / "sim.log").open("w") as log:
        subprocess.run([str(c) for c in command], env=env, cwd=folder, stdout=log, stderr=log)
    text = (folder / "sim.log").read_text(errors="replace")
    if not re.search(r"TESTS=1 PASS=1 FAIL=0", text) or a.delays and " 0 lines without a path" not in text:
        raise SystemExit(f"{name}: the simulation failed, see {folder}/sim.log")
    return json.loads((folder / "windows.json").read_text())


def power_library(folder, corner):
    """A copy of the SRAM's library without the clock-to-output delay. The energies are untouched.

    OpenSTA passes recorded activity on from the inputs of the timing graph and does not cross the SRAM, so it would
    treat the SRAM's 16 outputs and the 56 buffers behind them as still. Without this delay they are inputs of the graph.
    """
    text = (MACRO / f"{MACRO.name}_{CORNERS[corner][1]}.lib").read_text()
    first = text.index("timing()", re.search(r"\bbus\s*\(A_DOUT\)", text).start())
    at, depth = text.index("{", first) + 1, 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    out = folder / f"sram_{corner}.lib"
    out.write_text(text[:first] + text[at:])
    return out


def opensta(a, folder, window, corner, tag):
    cells, _ = CORNERS[corner]
    lib = a.pdk_root / f"ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_{cells}.lib"
    script = folder / f"{tag}.tcl"
    script.write_text(f"""
read_liberty {lib}
read_liberty {power_library(folder, corner)}
read_verilog {a.netlist}
link_design tt_um_tripwire
read_spef {a.spef}
source {HERE}/tripwire_v110.sdc
read_vcd -scope tb_chip/u_dut -begin_time {window[0]} -end_time {window[1]} {folder}/chip.vcd
report_power -digits 6
set pins 0; set moving 0; set lost 0
foreach pin [get_pins -hierarchical *] {{
  if {{[get_property $pin direction] eq "internal"}} {{ continue }}
  lassign [get_property $pin activity] density duty origin
  incr pins
  if {{$origin eq "unknown"}} {{ incr lost }} elseif {{$density > 0}} {{ incr moving }}
}}
puts "PINS $pins MOVING $moving LOST $lost"
""")
    text = subprocess.run([a.sta, "-no_init", "-no_splash", "-exit", script], capture_output=True, text=True)
    (folder / f"{tag}.rpt").write_text(text.stdout + text.stderr)
    if text.returncode or "Error" in text.stdout + text.stderr:
        raise SystemExit(f"{folder.name} {tag}: OpenSTA failed, see {folder}/{tag}.rpt")
    row = lambda g: [float(x) * 1e3 for x in re.search(rf"^{g}\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", text.stdout, re.M).groups()]
    pins, moving, lost = map(int, re.search(r"PINS (\d+) MOVING (\d+) LOST (\d+)", text.stdout).groups())
    if lost:
        raise SystemExit(f"{folder.name} {tag}: {lost} pins have no activity")
    return {g.lower(): dict(zip(("internal", "switching", "leakage", "total"), row(g))) for g in GROUPS} | {"pins": pins, "pins_moving": moving}


def sram_model(corner):
    """The library's energies in pJ: a clock edge in each (men, wen, ren) state, and a rise or fall of each input."""
    text = (MACRO / f"{MACRO.name}_{CORNERS[corner][1]}.lib").read_text()

    def body(head):
        start = re.search(head, text)
        depth, at = 1, text.index("{", start.start()) + 1
        first = at
        while depth:
            depth += (text[at] == "{") - (text[at] == "}")
            at += 1
        return text[first:at]

    value = r"rise_power\(\"scalar\"\)\s*\{\s*values\s*\(([^)]+)\)\s*;\s*\}\s*fall_power\(\"scalar\"\)\s*\{\s*values\s*\(([^)]+)\)"
    clock = {}
    for when, rise, fall in re.findall(rf'when\s*:\s*"([^"]+)";\s*{value}', body(r"\bpin\s*\(A_CLK\)")):
        parts = [p.strip() for p in when.split("&")]
        clock[tuple(int(f"A_{pin}" in parts) for pin in ("MEN", "WEN", "REN"))] = float(rise) + float(fall)
    assert set(clock) == set(itertools.product((0, 1), repeat=3))
    pins = {}
    for column, head in (("wen", r"\bpin\s*\(A_WEN\)"), ("ren", r"\bpin\s*\(A_REN\)"), ("addr", r"\bpin\s*\(A_ADDR\[8:0\]\)"),
                         ("din", r"\bpin\s*\(A_DIN\[15:0\]\)")):
        found = {when.strip(): (float(r), float(f)) for when, r, f in re.findall(rf'when\s*:\s*"([^"]+)";\s*{value}', body(head))}
        pins[column] = {"1": found["A_MEN"], "0": found["!A_MEN"]}
    both = tuple(float(x) for x in re.search(value, body(r"\bpin\s*\(A_MEN\)")).groups())
    pins["men"] = {"1": both, "0": both}
    return clock, pins, float(re.search(r"^\s*cell_leakage_power\s*:\s*([\d.]+)", text, re.M)[1]) * 1e-6


def sram_exact(folder, window, corner):
    clock, pins, leakage = sram_model(corner)
    rows = [r for r in csv.DictReader((folder / "sram.csv").open()) if window[0] <= int(r["time_ps"]) <= window[1] + 1500]
    rows = [r for r in rows if int(r["time_ps"]) > window[0]]
    clocks = round((window[1] - window[0]) / CLOCK_PS)
    rows = rows[:clocks]
    assert len(rows) == clocks, (len(rows), clocks)
    assert all(int(b["time_ps"]) - int(x["time_ps"]) == CLOCK_PS for x, b in zip(rows, rows[1:])), "a clock is missing"
    states = Counter((int(r["men"]), int(r["wen"]), int(r["ren"])) for r in rows)
    assert all(s[1] != s[2] for s in states), "WEN and REN are opposites on this chip"
    access = sum(n * clock[s] for s, n in states.items() if s[0])
    waiting = sum(n * clock[s] for s, n in states.items() if not s[0])
    toggles = 0.0
    for x, y in zip(rows, rows[1:]):
        for column, energy in pins.items():
            for before, after in zip(x[column], y[column]):
                if before != after:
                    toggles += energy[y["men"]][after == "0"]
    ns = (window[1] - window[0]) / 1e3
    parts = {"accesses": access, "clock_without_access": waiting, "input_toggles": toggles, "leakage": leakage * ns}
    addresses = Counter(int(r["addr"], 2) for r in rows if r["men"] == "1")
    return {"clocks": clocks, "reads": states[(1, 0, 1)], "writes": states[(1, 1, 0)], "different_addresses": len(addresses),
            "energy_pj": parts, "power_mw": sum(parts.values()) / ns}


def summary(result, corner):
    """Whole-chip power in mW with the SRAM counted exactly, and energy in nJ for each delivered byte."""
    parts = {}
    for name in ("quiet", "active"):
        p = result[corner][name]
        sram = p["sram_exact"]["power_mw"] + p["macro"]["switching"]
        parts[name] = {"sequential": p["sequential"]["total"], "clock": p["clock"]["total"], "logic": p["combinational"]["total"],
                       "sram": sram, "total": p["total"]["total"] - p["macro"]["total"] + sram}
    us, count = result[corner]["active"]["ns"] / 1e3, result["delivered_bytes"]
    if count:
        parts["nj_per_byte"] = parts["active"]["total"] * us / count
        parts["nj_per_byte_over_quiet"] = (parts["active"]["total"] - parts["quiet"]["total"]) * us / count
        parts["sram_nj_per_byte"] = parts["active"]["sram"] * us / count
    return parts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("netlist", "spef", "pdk-root", "icarus", "sta", "out"):
        ap.add_argument(f"--{name}", type=lambda p: Path(p).resolve(), required=True)
    ap.add_argument("--delays", type=lambda p: Path(p).resolve())
    ap.add_argument("--corners", default="typ")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--keep", action="store_true", help="keep the recordings (100 MB to 1 GB each)")
    ap.add_argument("--reuse", action="store_true", help="use a recording kept by an earlier run")
    ap.add_argument("workloads", nargs="+")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if not a.reuse:
        compile_bench(a, a.out)

    def one(name):
        folder = a.out / name
        w = json.loads((folder / "windows.json").read_text()) if a.reuse else simulate(a, a.out, name)
        result = {"workload": name, "delays": bool(a.delays), "delivered_bytes": w["delivered_bytes"], "delivered_means": w["delivered_means"]}
        for corner in a.corners.split(","):
            result[corner] = {}
            for part in ("quiet", "active"):
                result[corner][part] = opensta(a, folder, w[part], corner, f"{corner}_{part}") | {
                    "ns": (w[part][1] - w[part][0]) / 1e3, "sram_exact": sram_exact(folder, w[part], corner)}
            result[corner]["summary"] = summary(result, corner)
        if not a.keep and not a.reuse:
            (folder / "chip.vcd").unlink()
        (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
        t = result[a.corners.split(",")[0]]
        s = t["active"]["sram_exact"]
        print(f"{name}: quiet {t['summary']['quiet']['total']:.3f} mW, active {t['summary']['active']['total']:.3f} mW, "
              f"{s['reads']} reads, {s['writes']} writes in {s['clocks']} clocks", flush=True)

    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, a.workloads))


if __name__ == "__main__":
    main()
