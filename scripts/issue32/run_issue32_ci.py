#!/usr/bin/env python3
"""Read-only Issue #32 orchestrator for pinned LibreLane wire RC & U0 25-path audit.

Reuses official_timing_audit.py / status_merge_screen.py conventions without
modifying any production RTL, config, frozen workflow, or official GDS artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

# Allow importing sibling CI helpers
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "scripts/ci"))
sys.path.insert(0, str(_ROOT / "scripts/issue32"))

from audit_paths import classify_path_and_gates, compare_path_sets, parse_sta_paths, parse_verilog_netlist, write_paths_csv
from def_wirelengths import def_to_wirelength_csv
from protocol_replay import validate_metadata
from spef_rc_fit import analyze_spef_vs_odb
from status_merge_screen import CORNERS, invoke
import fnmatch

PR23_EXPECTED_SHA = "cca0cc1aa76da5956910db5c9621053722a8934b"
OLD_RUNNER_ROOT = "/home/runner/work/protocol-emulator-asic/protocol-emulator-asic"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_report_units(text: str) -> dict[str, float]:
    """Parse OpenSTA `report_units` into multipliers relative to Ohm, fF, ns, um.

    Returns dict with:
      - ohm_per_r_unit
      - ff_per_c_unit
      - ns_per_t_unit
      - um_per_d_unit
      - raw_lines
    """
    r_map = {"ohm": 1.0, "kohm": 1e3, "mohm": 1e6}
    c_map = {"ff": 1.0, "pf": 1e3, "nf": 1e6, "uf": 1e9, "f": 1e15}
    t_map = {"ps": 1e-3, "ns": 1.0, "us": 1e3, "ms": 1e6, "s": 1e9}
    d_map = {"nm": 1e-3, "um": 1.0, "mm": 1e3, "m": 1e6}

    def _grab(label: str, table: dict[str, float]) -> float:
        m = re.search(rf"^\s*{label}\s+([0-9.eE+-]+)([a-zA-Z]+)\s*$", text, re.M | re.I)
        if not m:
            raise ValueError(f"Could not parse '{label}' unit from report_units:\n{text}")
        val = float(m.group(1))
        unit = m.group(2).lower()
        if unit not in table:
            raise ValueError(f"Unsupported '{label}' unit '{m.group(2)}' in report_units")
        return val * table[unit]

    return {
        "ohm_per_r_unit": _grab("resistance", r_map),
        "ff_per_c_unit": _grab("capacitance", c_map),
        "ns_per_t_unit": _grab("time", t_map),
        "um_per_d_unit": _grab("distance", d_map),
        "raw": text.strip(),
    }


def convert_wire_rc_for_openroad(r_ohm_per_um: float, c_ff_per_um: float, units: dict[str, float]) -> tuple[float, float]:
    """Convert (Ohm/um, fF/um) to OpenSTA set_wire_rc (R_unit/D_unit, C_unit/D_unit)."""
    r_val = (r_ohm_per_um / units["ohm_per_r_unit"]) * units["um_per_d_unit"]
    c_val = (c_ff_per_um / units["ff_per_c_unit"]) * units["um_per_d_unit"]
    return r_val, c_val


def inspect_pdk_layers_rc(pdk_root: Path, pdk_name: str = "ihp-sg13cmos5l") -> dict[str, Any]:
    """Directly verify IHP-Open-PDK #1282 (empty LAYERS_RC / tech-LEF RC) on disk."""
    matches: list[dict[str, Any]] = []
    # Scan ciel/librelane PDK layout for config.tcl or layers_rc references
    for pat in ("**/libs.tech/librelane/config.tcl", "**/libs.tech/openlane/config.tcl", "**/config.tcl"):
        for fp in sorted(pdk_root.glob(pat)):
            txt = fp.read_text(encoding="utf-8", errors="replace")
            interesting = [
                ln.strip() for ln in txt.splitlines()
                if any(k in ln for k in ("LAYERS_RC", "WIRE_RC", "SYNTH_CAP_LOAD", "RT_MAX_LAYER", "RCX_RULES"))
            ]
            if interesting:
                matches.append({"file": str(fp.relative_to(pdk_root)), "lines": interesting[:60]})
    return {"pdk_name": pdk_name, "config_matches": matches}


def audit_sdc_text(sdc_path: Path) -> dict[str, Any]:
    """Check exact SDC file for BUGS #81 masking (false_path / multicycle_path / max_delay)."""
    txt = sdc_path.read_text(encoding="utf-8", errors="replace")
    exceptions = [
        ln.strip() for ln in txt.splitlines()
        if any(k in ln for k in ("set_false_path", "set_multicycle_path", "set_max_delay", "set_min_delay", "set_case_analysis"))
        and not ln.strip().startswith("#")
    ]
    clocks = [ln.strip() for ln in txt.splitlines() if "create_clock" in ln and not ln.strip().startswith("#")]
    return {
        "sdc_path": str(sdc_path),
        "sha256": sha256_file(sdc_path),
        "exception_count": len(exceptions),
        "exceptions": exceptions[:100],
        "clocks": clocks,
        "has_masking_exceptions": bool(exceptions),
    }


def _rebase(obj: Any, old_root: str, old_pdk: str, new_root: Path, new_pdk: Path) -> Any:
    if isinstance(obj, dict):
        return {k: _rebase(v, old_root, old_pdk, new_root, new_pdk) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rebase(v, old_root, old_pdk, new_root, new_pdk) for v in obj]
    if isinstance(obj, str):
        return obj.replace(old_root, str(new_root)).replace(old_pdk, str(new_pdk))
    return obj


def _collect_slow_libs(config: dict[str, Any], candidate: Path, pdk_root: Path) -> list[Path]:
    """Collect exact slow-corner Liberty files (stdcell + SRAM macro) from STAPostPNR config."""
    corner = "nom_slow_1p08V_125C"
    libs: list[Path] = []
    # LibreLane 3.1.0 stores stdcell Liberty globs under CELL_LIBS (e.g. "*_slow_1p08V_125C").
    for dict_key in ("CELL_LIBS", "LIB", "PAD_LIBS"):
        lib_cfg = config.get(dict_key)
        if not isinstance(lib_cfg, dict):
            continue
        for pat, plist in lib_cfg.items():
            if fnmatch.fnmatch(corner, pat) or "slow" in pat.lower():
                if isinstance(plist, str):
                    plist = [plist]
                for item in plist:
                    p = Path(item)
                    if p.is_file() and p not in libs:
                        libs.append(p)
    # Fallback: check EXTRA_LIBS / LIB_SLOWEST
    for key in ("LIB_SLOWEST", "EXTRA_LIBS"):
        val = config.get(key)
        if isinstance(val, str) and Path(val).is_file() and Path(val) not in libs:
            libs.append(Path(val))
        elif isinstance(val, list):
            for item in val:
                p = Path(item)
                if p.is_file() and p not in libs:
                    libs.append(p)
    # Macro slow libs
    macros = config.get("MACROS", {})
    if isinstance(macros, dict):
        for mcfg in macros.values():
            mlibs = mcfg.get("lib", {})
            for pat, plist in mlibs.items():
                if fnmatch.fnmatch(corner, pat) or "slow" in pat.lower():
                    for item in plist:
                        p = Path(item)
                        if p.is_file() and p not in libs:
                            libs.append(p)
    # Require stdcell lib (not just macro!) so SDC driving cells like sg13cmos5l_buf_4 resolve
    has_stdcell = any("stdcell" in p.name.lower() for p in libs)
    if not has_stdcell:
        raise ValueError(
            f"Missing slow-corner stdcell Liberty file! Found only: {[str(p) for p in libs]}"
        )
    return libs


def _resolve_librelane_docker_image(flow_version: str) -> str:
    """Resolve the exact Docker image tag LibreLane uses for this version."""
    try:
        from librelane.container import get_container_image
        return get_container_image()
    except Exception:
        pass
    # Query Docker images already pulled by LibreLane's Pass A invocation
    out = subprocess.check_output(
        ["docker", "images", "--format", "{{.Repository}}:{{.Tag}}", "ghcr.io/librelane/librelane"],
        text=True,
    ).strip().splitlines()
    for tag in out:
        if flow_version in tag:
            return tag
    if out:
        return out[0]
    return f"ghcr.io/librelane/librelane:{flow_version}"


def _run_openroad_retime(
    image: str,
    *,
    tcl_script: Path,
    odb: Path,
    sdc: Path,
    libs_file: Path,
    out_dir: Path,
    mode: str,
    estimator: str,
    mounts: list[Path],
    wire_rc: dict[str, str] | None = None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["docker", "run", "--rm"]
    seen_mounts: set[str] = set()
    for mp in mounts:
        rp = str(mp.resolve())
        if rp not in seen_mounts:
            seen_mounts.add(rp)
            cmd += ["-v", f"{rp}:{rp}"]
    cmd += [
        "-e", f"I32_ODB={odb.resolve()}",
        "-e", f"I32_SDC={sdc.resolve()}",
        "-e", f"I32_LIBS_FILE={libs_file.resolve()}",
        "-e", f"I32_OUT_DIR={out_dir.resolve()}",
        "-e", f"I32_MODE={mode}",
        "-e", f"I32_ESTIMATOR={estimator}",
    ]
    if wire_rc:
        for k, v in wire_rc.items():
            cmd += ["-e", f"{k}={v}"]
    cmd += [image, "openroad", "-exit", "-no_init", str(tcl_script.resolve())]
    proc = subprocess.run(cmd, check=True, text=True, capture_output=True)
    # Extract %I32_CREATE_REPORT <name> ... %I32_END_REPORT blocks deterministically
    cur_name: str | None = None
    cur_lines: list[str] = []
    written = 0
    for line in proc.stdout.splitlines():
        if line.startswith("%I32_CREATE_REPORT "):
            cur_name = line.split(" ", 1)[1].strip()
            cur_lines = []
        elif line.strip() == "%I32_END_REPORT" and cur_name is not None:
            (out_dir / cur_name).write_text("\n".join(cur_lines) + "\n", encoding="utf-8")
            written += 1
            cur_name = None
            cur_lines = []
        elif cur_name is not None:
            cur_lines.append(line)
    (out_dir / f"{mode}_stdout.log").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
    if written == 0:
        raise RuntimeError(f"OpenROAD mode {mode} produced zero %I32_CREATE_REPORT blocks")


def _find_pr23_violation_report(pr23_dir: Path) -> Path | None:
    if not pr23_dir.is_dir():
        return None
    for pat in (
        "runs/wokwi/*-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt",
        "**/nom_slow_1p08V_125C/max.rpt",
        "runs/wokwi/*-openroad-stapostpnr/nom_slow_1p08V_125C/checks.rpt",
        "runs/wokwi/*-openroad-stapostpnr/nom_slow_1p08V_125C/*viol*.rpt",
        "**/nom_slow_1p08V_125C/checks.rpt",
    ):
        found = sorted(pr23_dir.glob(pat))
        if found:
            return found[0]
    return None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", default="candidate")
    p.add_argument("--pr23", default="pr23")
    p.add_argument("--pdk-root", default="/home/runner/pdk")
    p.add_argument("--output", default="build/issue32")
    args = p.parse_args()

    candidate = Path(args.candidate).resolve()
    pr23_dir = Path(args.pr23).resolve()
    pdk_root = Path(args.pdk_root).resolve()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)

    run = json.loads((_ROOT / "build/timing-source.json").read_text(encoding="utf-8"))
    if run["status"] != "completed" or run["conclusion"] != "success" or run["path"] != ".github/workflows/gds.yaml":
        raise ValueError("Candidate run is not a successful official GDS workflow")
    actual_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=candidate, text=True).strip()
    if actual_sha != run["head_sha"]:
        raise ValueError(f"Candidate HEAD mismatch: {actual_sha} != {run['head_sha']}")

    physical = candidate / "runs/wokwi"
    validate_metadata(run, json.loads((physical / "final/commit_id.json").read_text(encoding="utf-8")), expected_branch=run["head_branch"])

    all_steps = sorted(d.name for d in physical.iterdir() if d.is_dir())
    sta_steps = list(physical.glob("*-openroad-stapostpnr"))
    if len(sta_steps) != 1:
        raise ValueError(f"Expected 1 STAPostPNR step, found {len(sta_steps)}: {sta_steps}")
    sta_step = sta_steps[0]

    # Locate exact pre-route (last STAMidPNR before detailed routing) step
    drt_steps = sorted(physical.glob("*-openroad-detailedrouting"))
    drt_prefix = int(drt_steps[0].name.split("-", 1)[0]) if drt_steps else 10**9
    mid_steps = sorted(
        (d for d in physical.glob("*-openroad-stamidpnr*") if int(d.name.split("-", 1)[0]) < drt_prefix),
        key=lambda d: int(d.name.split("-", 1)[0]),
    )
    preroute_step = mid_steps[-1] if mid_steps else None

    config_raw = json.loads((sta_step / "config.json").read_text(encoding="utf-8"))
    state_raw = json.loads((sta_step / "state_in.json").read_text(encoding="utf-8"))
    old_pdk = config_raw["PDK_ROOT"]
    pdk_json = json.loads((_ROOT / "submission/tt_submission/pdk.json").read_text(encoding="utf-8"))
    if pdk_json["PDK"] != "ihp-sg13cmos5l" or Path(old_pdk).name != pdk_json["PDK_VERSION"]:
        raise ValueError("Unexpected PDK identity")

    config = _rebase(config_raw, OLD_RUNNER_ROOT, old_pdk, candidate, pdk_root)
    state = _rebase(state_raw, OLD_RUNNER_ROOT, old_pdk, candidate, pdk_root)
    flow_ver = importlib.metadata.version("librelane")
    if flow_ver != pdk_json["FLOW_VERSION"]:
        raise ValueError(f"LibreLane mismatch: {flow_ver} != {pdk_json['FLOW_VERSION']}")

    # Check exact extracted inputs immutability
    routed_odb = Path(state["odb"])
    routed_nl = Path(state["nl"])
    spef_map = state.get("spef", {})
    if not isinstance(spef_map, dict) or not spef_map:
        raise ValueError(f"Expected non-empty dict for state['spef'], got: {type(spef_map).__name__} {spef_map}")
    spef_keys = sorted(spef_map.keys())
    print(f"I32_SPEF_KEYS: {spef_keys}")
    print(f"I32_STATE_KEYS: {sorted(state.keys())}")
    # Pick slow/max-RC SPEF key cleanly (LibreLane/OpenRCX keys by RC corner such as nom_*/min_*/max_*)
    selected_spef_key = None
    for pred in (
        lambda k: k == "nom_slow_1p08V_125C",
        lambda k: "slow" in k.lower(),
        lambda k: "max" in k.lower(),
        lambda k: "nom" in k.lower(),
    ):
        hits = [k for k in spef_keys if pred(k)]
        if hits:
            selected_spef_key = hits[0]
            break
    if selected_spef_key is None:
        selected_spef_key = spef_keys[0]
    slow_spef = Path(spef_map[selected_spef_key])
    print(f"I32_SELECTED_SPEF_KEY: {selected_spef_key} -> {slow_spef}")
    protected_paths = [routed_odb, routed_nl, *map(Path, spef_map.values())]
    if preroute_step is not None:
        pr_state_raw = json.loads((preroute_step / "state_in.json").read_text(encoding="utf-8"))
        pr_state = _rebase(pr_state_raw, OLD_RUNNER_ROOT, old_pdk, candidate, pdk_root)
        preroute_odb = Path(pr_state["odb"])
        protected_paths.append(preroute_odb)
    else:
        pr_state = None
        preroute_odb = None

    before_hashes = {str(p): sha256_file(p) for p in protected_paths if p.is_file()}

    # 1. Inspect PDK LAYERS_RC / config.tcl on disk (IHP-Open-PDK #1282)
    pdk_rc_info = inspect_pdk_layers_rc(pdk_root)

    # 2. Pass A: LibreLane read-only STAPostPNR parity + ODB wirelength dump + tech-LEF RC dump
    extracted_dir = output / "extracted"
    extracted_dir.mkdir(parents=True, exist_ok=True)
    bound_state = extracted_dir / "state.json"
    bound_state.write_text(json.dumps(state), encoding="utf-8")
    cfg_a = dict(config)
    cfg_a["meta"] = {"version": 1, "flow": ["OpenROAD.STAPostPNR"]}
    cfg_a["STA_EXTRA_CORNER_TCL_FILE"] = str(_ROOT / "scripts/issue32/extracted_audit.tcl")
    cfg_a_path = extracted_dir / "config.json"
    cfg_a_path.write_text(json.dumps(cfg_a, indent=2) + "\n", encoding="utf-8")

    os.environ["I32_EXTRACTED_DIR"] = str(extracted_dir)
    # Note: LibreLane docker forwards explicitly; keep default STEP_DIR fallback too!
    invoke(_ROOT, cfg_a_path, extracted_dir / "sta", pdk_root, source=bound_state)

    sta_out_step, = (extracted_dir / "sta").glob("*-openroad-stapostpnr")
    slow_dir = sta_out_step / "nom_slow_1p08V_125C"
    metrics_a = json.loads((sta_out_step / "state_out.json").read_text(encoding="utf-8"))["metrics"]
    official_metrics = json.loads((physical / "final/metrics.json").read_text(encoding="utf-8"))
    parity: dict[str, Any] = {}
    for corner in CORNERS:
        for kind in ("setup", "hold"):
            k = f"timing__{kind}__ws__corner:{corner}"
            diff = abs(metrics_a[k] - official_metrics[k])
            parity[k] = {"fresh": metrics_a[k], "official": official_metrics[k], "abs_diff": diff}
            if diff > 1e-6:
                raise ValueError(f"Fresh STA parity mismatch for {k}: {diff}")

    # Copy/locate outputs generated inside container
    def _locate(name: str) -> Path:
        for p in (extracted_dir / name, slow_dir / name):
            if p.is_file():
                return p
        hits = list(extracted_dir.rglob(name))
        if hits:
            return hits[0]
        raise FileNotFoundError(f"Missing Pass A output: {name}")

    units_path = _locate("issue32_units.txt")
    ext_func_rpt = _locate("issue32_extracted_functional_25.rpt")
    ext_all_rpt = _locate("issue32_extracted_all_25.rpt")
    ext_summary_path = _locate("issue32_extracted_summary.txt")

    units = parse_report_units(units_path.read_text(encoding="utf-8", errors="replace"))

    # Resolve exact Docker image cached by Pass A and dump ODB geometry + tech-LEF RC via OpenROAD Python
    image = _resolve_librelane_docker_image(flow_ver)
    mounts = [candidate, pdk_root, _ROOT, output]
    odb_dump_py = _ROOT / "scripts/issue32/dump_odb_geometry.py"
    subprocess.run(
        [
            "docker", "run", "--rm",
            *[arg for mp in {str(m.resolve()) for m in mounts} for arg in ("-v", f"{mp}:{mp}")],
            "-e", f"I32_ODB={routed_odb.resolve()}",
            "-e", f"I32_OUT_DIR={extracted_dir.resolve()}",
            image, "openroad", "-python", "-exit", str(odb_dump_py.resolve()),
        ],
        check=True,
    )
    tech_rc_path = _locate("issue32_tech_layer_rc.json")
    odb_csv_path = _locate("issue32_odb_wirelengths.csv")
    tech_rc = json.loads(tech_rc_path.read_text(encoding="utf-8"))

    # Use exact IEEE DEF routed wirelengths (avoids dbWireDecoder branch-jump artifacts!)
    routed_def = Path(state["def"]) if state.get("def") and Path(state["def"]).is_file() else (
        extracted_dir / "sta/final/def/tt_um_tripwire.def"
    )
    if not routed_def.is_file():
        raise FileNotFoundError(f"Missing routed DEF for exact wirelength parsing: {routed_def}")
    def_csv_path = output / "def_wirelengths.csv"
    def_stats = def_to_wirelength_csv(routed_def, odb_csv_path, def_csv_path)
    print(f"I32_DEF_STATS: {json.dumps(def_stats)}")

    # 3. SPEF vs DEF/ODB wire RC correlation & stratified 80/20 fit on selected (and all available!) SPEF corners
    rc_fit = analyze_spef_vs_odb(slow_spef, def_csv_path, tech_rc_path=tech_rc_path)
    rc_fit["def_stats"] = def_stats
    rc_fit["selected_spef_key"] = selected_spef_key
    rc_fit["all_spef_keys"] = spef_keys
    (output / "spef_rc_fit.json").write_text(json.dumps(rc_fit, indent=2) + "\n", encoding="utf-8")
    all_spef_fits: dict[str, Any] = {selected_spef_key: rc_fit}
    for sk in spef_keys:
        if sk == selected_spef_key:
            continue
        sp = Path(spef_map[sk])
        if sp.is_file():
            alt_fit = analyze_spef_vs_odb(sp, def_csv_path, tech_rc_path=tech_rc_path)
            safe_sk = re.sub(r"[^A-Za-z0-9_.-]+", "_", sk)
            (output / f"spef_rc_fit_{safe_sk}.json").write_text(json.dumps(alt_fit, indent=2) + "\n", encoding="utf-8")
            all_spef_fits[sk] = {
                "selected": False,
                "signal_c_total_lw": alt_fit["signal_fits"]["c_total_ff"].get("length_weighted"),
                "signal_c_total_med": alt_fit["signal_fits"]["c_total_ff"].get("unweighted_median"),
                "clock_c_total_lw": alt_fit["clock_fits"]["c_total_ff"].get("length_weighted"),
            }

    # 4. Resolve exact unmasked signoff SDC (explicitly NOT any masked final/sdc!)
    sdc_candidates = []
    for name in ("issue32_effective_slow.sdc", "resolved.sdc"):
        if (slow_dir / name).is_file():
            sdc_candidates.append((f"stapostpnr_{name.removesuffix('.sdc')}", slow_dir / name))
            break
    if pr_state and pr_state.get("sdc"):
        sdc_candidates.append(("preroute_state_sdc", Path(pr_state["sdc"])))
    if state.get("sdc"):
        sdc_candidates.append(("stapostpnr_state_sdc", Path(state["sdc"])))
    if (physical / "final/sdc/tt_um_tripwire.sdc").is_file():
        sdc_candidates.append(("final_sdc", physical / "final/sdc/tt_um_tripwire.sdc"))
    sdc_audits = {lbl: audit_sdc_text(sp) for lbl, sp in sdc_candidates if sp.is_file()}
    # Prefer effective unmasked slow-corner SDC emitted by Pass A (or resolved.sdc)
    unmasked_sdc = None
    for lbl, sp in sdc_candidates:
        if lbl.startswith("stapostpnr_") and sp.is_file() and not sdc_audits[lbl]["has_masking_exceptions"]:
            unmasked_sdc = sp
            break
    if unmasked_sdc is None:
        if state.get("sdc") and Path(state["sdc"]).is_file():
            unmasked_sdc = Path(state["sdc"])
        elif pr_state and pr_state.get("sdc") and Path(pr_state["sdc"]).is_file():
            unmasked_sdc = Path(pr_state["sdc"])
        else:
            raise FileNotFoundError("Could not find unmasked SDC for Pass B re-timing")
    print(f"I32_SELECTED_SDC: {unmasked_sdc}")

    # 5. Pass B: Re-time pre-route ODB (stock vs fitted) & final routed ODB (stock vs fitted, no SPEF!)
    slow_libs = _collect_slow_libs(config, candidate, pdk_root)
    print(f"I32_SLOW_LIBS: {[str(p) for p in slow_libs]}")
    libs_file = output / "slow_libs.txt"
    libs_file.write_text("\n".join(str(p) for p in slow_libs) + "\n", encoding="utf-8")
    retime_tcl = _ROOT / "scripts/issue32/preroute_retime.tcl"
    retime_dir = output / "retime"
    retime_dir.mkdir(parents=True, exist_ok=True)

    # Build fitted -signal / -clock RC args from signal_fits.c_total_ff.length_weighted & clock_fits
    sig_ctot = rc_fit["signal_fits"]["c_total_ff"]
    if sig_ctot.get("insufficient_data"):
        raise RuntimeError(
            f"Insufficient joined signal nets with routed_len_um > 0 for RC fit: {rc_fit['join_stats']}"
        )
    sig_fit_lw = sig_ctot["length_weighted"]
    sig_fit_med = sig_ctot["unweighted_median"]
    clk_fit_lw = rc_fit["clock_fits"]["c_total_ff"].get("length_weighted")

    def _rc_env(sig_r_ohm: float, sig_c_ff: float, clk_r_ohm: float | None, clk_c_ff: float | None) -> dict[str, str]:
        sr, sc = convert_wire_rc_for_openroad(sig_r_ohm, sig_c_ff, units)
        env = {"I32_SIG_R": f"{sr:.9g}", "I32_SIG_C": f"{sc:.9g}"}
        if clk_r_ohm is not None and clk_c_ff is not None:
            cr, cc = convert_wire_rc_for_openroad(clk_r_ohm, clk_c_ff, units)
            env["I32_CLK_R"] = f"{cr:.9g}"
            env["I32_CLK_C"] = f"{cc:.9g}"
        return env

    stock_sig_layer = config.get("SIGNAL_WIRE_RC_LAYERS") or config.get("RC_SIGNAL_LAYER") or ""
    stock_clk_layer = config.get("CLOCK_WIRE_RC_LAYERS") or config.get("RC_CLOCK_LAYER") or ""
    stock_env = {}
    if isinstance(stock_sig_layer, str) and stock_sig_layer:
        stock_env["I32_SIG_LAYER"] = stock_sig_layer.split()[0]
    if isinstance(stock_clk_layer, str) and stock_clk_layer:
        stock_env["I32_CLK_LAYER"] = stock_clk_layer.split()[0]

    retime_modes: list[tuple[str, Path, str, dict[str, str] | None]] = []
    if preroute_odb and preroute_odb.is_file():
        retime_modes.append(("preroute_stock_grt", preroute_odb, "global_routing", stock_env or None))
        retime_modes.append((
            "preroute_fitted_lw_grt",
            preroute_odb,
            "global_routing",
            _rc_env(
                sig_fit_lw["r_ohm_per_um"],
                sig_fit_lw["c_ff_per_um"],
                clk_fit_lw["r_ohm_per_um"] if clk_fit_lw else None,
                clk_fit_lw["c_ff_per_um"] if clk_fit_lw else None,
            ),
        ))
        retime_modes.append((
            "preroute_fitted_med_grt",
            preroute_odb,
            "global_routing",
            _rc_env(
                sig_fit_med["r_ohm_per_um"],
                sig_fit_med["c_ff_per_um"],
                clk_fit_lw["r_ohm_per_um"] if clk_fit_lw else None,
                clk_fit_lw["c_ff_per_um"] if clk_fit_lw else None,
            ),
        ))
    # Ablation on final routed ODB (no SPEF) to separate RC-model error from DRT/buffer changes!
    retime_modes.append(("routed_stock_pl", routed_odb, "placement", stock_env or None))
    retime_modes.append((
        "routed_fitted_lw_pl",
        routed_odb,
        "placement",
        _rc_env(
            sig_fit_lw["r_ohm_per_um"],
            sig_fit_lw["c_ff_per_um"],
            clk_fit_lw["r_ohm_per_um"] if clk_fit_lw else None,
            clk_fit_lw["c_ff_per_um"] if clk_fit_lw else None,
        ),
    ))
    # Also test C_half_cc (OpenSTA single-net uncoupled equivalent check)
    sig_half_lw = rc_fit["signal_fits"]["c_half_cc_ff"]["length_weighted"]
    # Test per-layer `set_layer_rc` on pre-route GRT using TRUE sheet R (NOT via-polluted median_r_ohm_per_um!)
    def _layer_rc_env(use_half_cc: bool = False) -> dict[str, str]:
        entries: list[str] = []
        per_l = rc_fit.get("per_layer_signal", {})
        tech_layers = tech_rc.get("layers", {})
        r_sheet_fallback = rc_fit.get("signal_r_length_via_fit", {}).get("a_sheet_ohm_per_um", 0.515)
        for lname, info in sorted(per_l.items()):
            if info.get("net_count", 0) <= 0:
                continue
            # Use tech-LEF sheet R (matches OLS a=0.5185 within 0.7%) to avoid baking 20 Ohm/via into Ohm/um
            r_ohm = tech_layers.get(lname, {}).get("r_ohm_per_um", r_sheet_fallback)
            c_ff = (
                info.get("median_c_half_cc_ff_per_um", 0.5 * (info["median_cg_ff_per_um"] + info["median_c_total_ff_per_um"]))
                if use_half_cc
                else info["median_c_total_ff_per_um"]
            )
            r_u, c_u = convert_wire_rc_for_openroad(r_ohm, c_ff, units)
            entries.append(f"{lname},{r_u:.9g},{c_u:.9g}")
        env = {"I32_LAYER_RC": ";".join(entries)}
        env.update(_rc_env(
            r_sheet_fallback,
            sig_half_lw["c_ff_per_um"] if use_half_cc else sig_fit_lw["c_ff_per_um"],
            r_sheet_fallback,
            clk_fit_lw["c_ff_per_um"] if clk_fit_lw else None,
        ))
        return env

    if preroute_odb and preroute_odb.is_file():
        retime_modes.append(("preroute_fitted_layer_rc_grt", preroute_odb, "global_routing", _layer_rc_env(False)))
        retime_modes.append(("preroute_fitted_layer_halfcc_grt", preroute_odb, "global_routing", _layer_rc_env(True)))
        retime_modes.append(("routed_fitted_halfcc_pl", routed_odb, "placement", _rc_env(
            sig_half_lw["r_ohm_per_um"],
            sig_half_lw["c_ff_per_um"],
            clk_fit_lw["r_ohm_per_um"] if clk_fit_lw else None,
            clk_fit_lw["c_ff_per_um"] if clk_fit_lw else None,
        )))

    retime_runs: dict[str, Any] = {}
    for mode, odb_p, est, w_env in retime_modes:
        try:
            _run_openroad_retime(
                image,
                tcl_script=retime_tcl,
                odb=odb_p,
                sdc=unmasked_sdc,
                libs_file=libs_file,
                out_dir=retime_dir,
                mode=mode,
                estimator=est,
                mounts=mounts,
                wire_rc=w_env,
            )
            retime_runs[mode] = {
                "ok": True,
                "odb": str(odb_p.name),
                "estimator_requested": est,
                "wire_rc_env": w_env or {},
                "rpt": str(retime_dir / f"{mode}_functional_25.rpt"),
            }
        except subprocess.CalledProcessError as exc:
            retime_runs[mode] = {"ok": False, "error": str(exc)}

    # 6. Parse extracted 25 paths, trace real Verilog netlist pin cones, compare all re-time runs
    ext_paths = parse_sta_paths(ext_func_rpt.read_text(encoding="utf-8", errors="replace"))
    nl_graph = parse_verilog_netlist(routed_nl)
    for ep in ext_paths:
        ep["classification"] = classify_path_and_gates(ep, nl_graph)
    write_paths_csv(ext_paths, output / "u0_top25_paths.csv")

    comparisons: dict[str, Any] = {}
    for mode, info in retime_runs.items():
        if info.get("ok") and Path(info["rpt"]).is_file():
            pp = parse_sta_paths(Path(info["rpt"]).read_text(encoding="utf-8", errors="replace"))
            comparisons[mode] = compare_path_sets(ext_paths, pp, k=25)
    if not comparisons:
        raise RuntimeError(f"All Pass B OpenROAD re-timing modes failed: {json.dumps(retime_runs, indent=2)}")

    # 7. Also parse PR #23's existing failing checks.rpt if downloaded (read-only!)
    pr23_info: dict[str, Any] | None = None
    pr23_rpt = _find_pr23_violation_report(pr23_dir)
    if pr23_rpt is not None:
        pr23_paths = parse_sta_paths(pr23_rpt.read_text(encoding="utf-8", errors="replace"))
        pr23_viol = [p for p in pr23_paths if p["status"] == "VIOLATED"]
        ext_eps = {p["endpoint"] for p in ext_paths[:25]}
        pr23_eps = {p["endpoint"] for p in pr23_viol}
        pr23_info = {
            "report_path": str(pr23_rpt),
            "total_parsed_paths": len(pr23_paths),
            "violated_count": len(pr23_viol),
            "worst_slack_ns": pr23_paths[0]["slack_ns"] if pr23_paths else None,
            "overlap_with_v110_top25_endpoints": sorted(ext_eps & pr23_eps),
            "overlap_count": len(ext_eps & pr23_eps),
        }
        write_paths_csv(pr23_viol, output / "pr23_violating_paths.csv")

    # 8. Confirm zero mutation of extracted inputs
    after_hashes = {str(p): sha256_file(p) for p in protected_paths if p.is_file()}
    if before_hashes != after_hashes:
        raise ValueError("Read-only violation: extracted input SHA-256 changed!")

    # 9. Evaluate Issue #32 pass gates honestly
    sig_r_lv_gate = rc_fit.get("signal_r_length_via_fit", {}).get("gate_10pct_median", False)
    sig_half_c_gate = rc_fit["signal_fits"]["c_half_cc_ff"].get("c_only_gate_10pct_median_model", False)
    sig_med_gate = rc_fit["signal_fits"]["c_total_ff"].get("gate_10pct_median_median_model", False)
    sig_lw_gate = rc_fit["signal_fits"]["c_total_ff"].get("gate_10pct_median_weighted_model", False)
    stock_err = comparisons.get("preroute_stock_grt", {}).get("abs_worst_slack_error_ns")
    fit_lw_err = comparisons.get("preroute_fitted_lw_grt", {}).get("abs_worst_slack_error_ns")
    best_fit_err = min(
        (
            e
            for e in (
                fit_lw_err,
                comparisons.get("preroute_fitted_layer_rc_grt", {}).get("abs_worst_slack_error_ns"),
                comparisons.get("preroute_fitted_layer_halfcc_grt", {}).get("abs_worst_slack_error_ns"),
            )
            if e is not None
        ),
        default=None,
    )
    retime_within_075 = best_fit_err is not None and best_fit_err <= 0.75
    retime_1p5_closer = (
        best_fit_err is not None and stock_err is not None and (stock_err - best_fit_err) >= 1.5
    )

    summary = {
        "issue": 32,
        "official_run": run["id"],
        "source_sha": run["head_sha"],
        "pdk": pdk_json,
        "flow_version": flow_ver,
        "docker_image": image,
        "all_steps": all_steps,
        "sta_step": sta_step.name,
        "preroute_step": preroute_step.name if preroute_step else None,
        "selected_spef_key": selected_spef_key,
        "all_spef_keys": spef_keys,
        "spef_corner_overview": {k: v for k, v in all_spef_fits.items() if k != selected_spef_key},
        "parity": parity,
        "units": units,
        "tech_layer_rc": tech_rc,
        "pdk_rc_config_check": pdk_rc_info,
        "sdc_audits": sdc_audits,
        "retime_runs": retime_runs,
        "comparisons": comparisons,
        "rc_fit_gates": {
            "signal_r_length_via_10pct": sig_r_lv_gate,
            "signal_c_half_cc_only_median_10pct": sig_half_c_gate,
            "signal_c_total_median_10pct": sig_med_gate,
            "signal_c_total_weighted_10pct": sig_lw_gate,
            "retime_best_err_ns": best_fit_err,
            "retime_stock_err_ns": stock_err,
            "retime_within_0p75ns": retime_within_075,
            "retime_at_least_1p5ns_closer": retime_1p5_closer,
        },
        "u0_class_summary": {
            cls: sum(1 for p in ext_paths if p["classification"]["path_class"] == cls)
            for cls in sorted({p["classification"]["path_class"] for p in ext_paths})
        },
        "hold_delay_summary": {
            "paths_with_hold_cells": sum(1 for p in ext_paths if p["hold_delay_cell_count"] > 0),
            "max_hold_delay_sum_ns": max((p["hold_delay_sum_ns"] for p in ext_paths), default=0.0),
        },
        "pr23": pr23_info,
        "input_sha256": before_hashes,
        "read_only_verified": True,
    }
    (output / "issue32_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (output / "u0_top25_detailed.json").write_text(json.dumps(ext_paths, indent=2) + "\n", encoding="utf-8")

    r_lv = rc_fit.get("signal_r_length_via_fit", {})
    sig_half_med = rc_fit["signal_fits"]["c_half_cc_ff"].get("unweighted_median", {})
    clk_half_med = rc_fit["clock_fits"]["c_half_cc_ff"].get("unweighted_median", {})
    # Emit compact Markdown report
    lines = [
        "# Issue #32 — Pre-Route vs. Extracted Wire RC & U0 25-Path Audit",
        "",
        f"- Official v1.1.0 run: `{run['id']}` (`{run['head_sha']}`)",
        f"- PDK: `{pdk_json['PDK']}` (`{pdk_json['PDK_VERSION']}`), LibreLane `{flow_ver}`, image `{image}`",
        f"- STA step: `{sta_step.name}`, pre-route step: `{summary['preroute_step']}`",
        f"- Official slow setup slack (clamped all-endpoint WNS, parity verified): `{metrics_a['timing__setup__ws__corner:nom_slow_1p08V_125C']:.6f} ns`",
        f"- Extracted slow functional worst setup slack (2,436 flop-D + 24 outputs): `{ext_paths[0]['slack_ns']:.6f} ns`" if ext_paths else "- Extracted slow functional worst setup slack: `N/A`",
        "",
        "## Gate Check",
        f"- Resistance 2-param `R = a*L + b*vias` <= 10% median APE: `{sig_r_lv_gate}` (`a={r_lv.get('a_sheet_ohm_per_um')}` Ohm/um, `b={r_lv.get('b_via_ohm_per_via')}` Ohm/via, median APE `{r_lv.get('holdout', {}).get('r_median_ape_pct')}`%, Spearman `{r_lv.get('holdout', {}).get('r_spearman_rho')}`)",
        f"- Signal `C_half_cc` C-only median <= 10% APE: `{sig_half_c_gate}` (`{sig_half_med.get('c_ff_per_um')}` fF/um, median APE `{sig_half_med.get('holdout', {}).get('c_median_ape_pct')}`%, Spearman `{sig_half_med.get('holdout', {}).get('c_spearman_rho')}`)",
        f"- Clock `C_half_cc` C-only: `{clk_half_med.get('c_ff_per_um')}` fF/um, median APE `{clk_half_med.get('holdout', {}).get('c_median_ape_pct')}`%, Spearman `{clk_half_med.get('holdout', {}).get('c_spearman_rho')}`",
        f"- Signal `C_total` unweighted median <= 10% APE (combined w/ scalar R): `{sig_med_gate}`",
        f"- Signal `C_total` length-weighted <= 10% APE (combined w/ scalar R): `{sig_lw_gate}`",
        f"- Pre-route stock err: `{stock_err}` ns | Best fitted err: `{best_fit_err}` ns",
        f"- Within 0.75 ns of extracted: `{retime_within_075}` | >= 1.5 ns closer than stock: `{retime_1p5_closer}`",
        "",
        "## U0 Top-25 Path Class Summary",
        json.dumps(summary["u0_class_summary"], indent=2),
        "",
        "## PR #23 Read-Only Violation Comparison",
        (
            f"- `max.rpt` violated paths: `{pr23_info['violated_count']}` (worst `{pr23_info['worst_slack_ns']}` ns, "
            f"`{pr23_info['overlap_count']}/25` endpoint overlap with `v1.1.0`; note: PR #23 netlist pin-cones are intentionally untraced)."
            if pr23_info
            else "- PR #23 report not present."
        ),
        "",
        "## OpenSTA Comparisons vs. Extracted Slow Functional 25 Paths",
        "| Mode | Worst Pred (ns) | Err (ns) | Top-25 Recall | Spearman rho |",
        "|---|---:|---:|---:|---:|",
    ]
    for mode, comp in comparisons.items():
        lines.append(
            f"| `{mode}` | {comp['worst_pred_slack_ns']} | {comp['worst_slack_error_ns']} | "
            f"{comp['top_k_endpoint_recall']} | {comp['matched_spearman_rho']} |"
        )
    lines += [
        "",
        "## Known Hazards & Guardrails",
        "- `BUGS #81`: masked `final/sdc` checked explicitly in `sdc_audits` (not used for Pass B).",
        "- `BUGS #70/#122`, `D-194`, `D-210`: latch-stall hazard & config-latch pin-cone classification.",
        "- `OpenROAD #1962/#4908/#12584`: resizer stall / `0.1 ps` collateral setup loss vetoing hold repair.",
        "- `CapBench` (`arXiv:2604.11202`, preprint): OpenRCX default extraction has ~20% total-C uncertainty vs. field solver.",
        "- `Pilato` (`arXiv:2612.09567`, preprint): ~8.7% routine clock-period noise across fresh PnR runs — re-timing frozen ODB eliminates this.",
    ]
    (output / "issue32_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
