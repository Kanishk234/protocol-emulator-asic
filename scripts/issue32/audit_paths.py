#!/usr/bin/env python3
"""OpenSTA 25-path parser, recall/Spearman evaluator, gap decomposer,
and real gate-level Verilog pin-cone tracer for Issue #32.

Never guesses settings_only from instance-name regexes alone: traces backward
through the actual structural netlist (*.nl.v) to every sequential/primary-input
launch driver in the fan-in cone and classifies explicitly.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import deque
from pathlib import Path
from typing import Any

from spef_rc_fit import spearman_rho

# Match standard OpenSTA report_checks header lines (re.M required for multi-line blocks!)
_START_RE = re.compile(r"^\s*Startpoint:\s+(\S+)(.*)$", re.M)
_END_RE = re.compile(r"^\s*Endpoint:\s+(\S+)(.*)$", re.M)
_GROUP_RE = re.compile(r"^\s*Path Group:\s+(\S+)\s*$", re.M)
_SLACK_RE = re.compile(r"^\s*([+-]?[0-9.eE+-]+)\s+slack\s+\((MET|VIOLATED)\)\s*$", re.M)
_ARRIVAL_RE = re.compile(r"^\s*([+-]?[0-9.eE+-]+)\s+data arrival time\s*$", re.M)
_REQUIRED_RE = re.compile(r"^\s*([+-]?[0-9.eE+-]+)\s+data required time\s*$", re.M)
# Standard data/clock row with -fields {slew cap input net fanout}:
# Real OpenSTA output prints Fanout & Cap on the DRIVER PIN row, and bare net name on the (net) row:
#   "     6    0.057938    0.192739    0.282244    3.673334 ^ wire14540/X (sg13cmos5l_buf_2)"
#   "                                                        net14539 (net)"
#   "                      0.193928    0.012882    3.686216 ^ _41100_/A_N (sg13cmos5l_nand2b_1)"
_NET_ROW_RE = re.compile(r"^\s*(?:(\d+)\s+([0-9.eE+-]+)\s+)?(\S+)\s+\(net\)\s*$")
_PIN_ROW_RE = re.compile(
    r"^\s*(?:(\d+)\s+([0-9.eE+-]+)\s+)?([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+([v^])\s+(\S+)\s+\(([^)]+)\)\s*$"
)
_BORROW_RE = re.compile(r"^\s*([+-]?[0-9.eE+-]+)\s+[0-9.eE+-]+\s+time given to startpoint\s*$")
_CLK_EDGE_RE = re.compile(r"^\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+clock\s+(\S+)\s+\((rise|fall)\s+edge\)\s*$")
_CLK_NET_DELAY_RE = re.compile(r"^\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+clock network delay\b")


def is_hold_delay_cell(cell_type: str) -> bool:
    ct = cell_type.lower()
    return "dlygate" in ct or "dlymetal" in ct or "clkdlybuf" in ct or ct.startswith("sg13cmos5l_dly")


def is_flop_cell(cell_type: str) -> bool:
    return cell_type.startswith("sg13cmos5l_df")


def is_latch_cell(cell_type: str) -> bool:
    return cell_type.startswith("sg13cmos5l_dl") and not is_hold_delay_cell(cell_type)


def is_sram_cell(cell_type: str) -> bool:
    return cell_type.startswith("RM_IHPSG13_")


def is_buffer_or_inv(cell_type: str) -> bool:
    ct = cell_type.lower()
    return "buf_" in ct or "inv_" in ct or "clkbuf" in ct


def parse_sta_paths(report_text: str) -> list[dict[str, Any]]:
    """Parse all path blocks from an OpenSTA full_clock_expanded report."""
    paths: list[dict[str, Any]] = []
    blocks = re.split(r"(?=^\s*Startpoint:\s+)", report_text, flags=re.M)
    for blk in blocks:
        if not blk.strip().startswith("Startpoint:"):
            continue
        sm = _START_RE.search(blk)
        em = _END_RE.search(blk)
        if not sm or not em:
            continue
        gm = _GROUP_RE.search(blk)
        slm = _SLACK_RE.search(blk)
        arm = _ARRIVAL_RE.search(blk)
        rqm = _REQUIRED_RE.search(blk)
        if not slm:
            continue

        startpoint = sm.group(1)
        start_desc = sm.group(2).strip()
        endpoint = em.group(1)
        end_desc = em.group(2).strip()

        in_data = False
        after_net = False
        prev_was_clock_section = True
        data_cells: list[dict[str, str]] = []
        hold_cells: list[dict[str, Any]] = []
        wire_delay_sum = 0.0
        cell_delay_sum = 0.0
        max_fanout = 0
        total_net_cap = 0.0
        launch_clk_edge = None
        capture_clk_edge = None
        launch_clk_delay = None
        capture_clk_delay = None
        launch_clk_pin_time = None
        capture_clk_pin_time = None
        latch_borrow_ns = 0.0
        clk_edge_seen = 0
        clk_delay_seen = 0
        seen_data_arrival = False

        for line in blk.splitlines():
            if "data arrival time" in line:
                in_data = False
                seen_data_arrival = True
                continue
            if "data required time" in line:
                break

            bm = _BORROW_RE.match(line)
            if bm and not seen_data_arrival:
                latch_borrow_ns = float(bm.group(1))
                continue

            cm = _CLK_EDGE_RE.match(line)
            if cm:
                val = float(cm.group(2))
                if not seen_data_arrival and clk_edge_seen == 0:
                    launch_clk_edge = val
                    clk_edge_seen = 1
                elif seen_data_arrival and capture_clk_edge is None:
                    capture_clk_edge = val
                continue

            cdm = _CLK_NET_DELAY_RE.match(line)
            if cdm:
                val = float(cdm.group(1))
                if not seen_data_arrival and clk_delay_seen == 0:
                    launch_clk_delay = val
                    clk_delay_seen = 1
                elif seen_data_arrival and capture_clk_delay is None:
                    capture_clk_delay = val
                continue

            if seen_data_arrival:
                pm_cap = _PIN_ROW_RE.match(line)
                if pm_cap:
                    _fo, _cap, _slew, _incr, time_s, _dir, pin_n, _ct = pm_cap.groups()
                    if pin_n.endswith(("/CLK", "/CK", "/GATE", "/G", "/GN", "/A_CLK")):
                        capture_clk_pin_time = float(time_s)
                continue

            nm = _NET_ROW_RE.match(line)
            if nm:
                if nm.group(1) and nm.group(2) and in_data:
                    max_fanout = max(max_fanout, int(nm.group(1)))
                    total_net_cap += float(nm.group(2))
                after_net = True
                continue

            pm = _PIN_ROW_RE.match(line)
            if pm:
                fo_s, cap_s, _slew_s, incr_s, time_s, _dir, pin_name, cell_type = pm.groups()
                incr = float(incr_s)
                if not in_data and pin_name.endswith(("/CLK", "/CK", "/GATE", "/G", "/GN", "/A_CLK")):
                    if pin_name == startpoint or pin_name.startswith(startpoint + "/"):
                        launch_clk_pin_time = float(time_s)
                    after_net = False
                    continue
                if (
                    not in_data
                    and (pin_name == startpoint or pin_name.startswith(startpoint + "/"))
                    and not pin_name.endswith(("/CLK", "/CK", "/GATE", "/G", "/GN", "/A_CLK"))
                    and (
                        is_flop_cell(cell_type)
                        or is_latch_cell(cell_type)
                        or is_sram_cell(cell_type)
                        or cell_type in ("in", "out")
                    )
                ):
                    in_data = True
                    prev_was_clock_section = False
                    after_net = False
                    if fo_s and cap_s:
                        max_fanout = max(max_fanout, int(fo_s))
                        total_net_cap += float(cap_s)
                    # Startpoint clock-to-Q is cell delay when pin is sequential output
                    cell_delay_sum += incr
                    continue
                if "clock network delay" in line:
                    after_net = False
                    continue
                if in_data:
                    if after_net:
                        # OpenSTA attributes wire RC delay from driver to sink onto the sink input pin row
                        wire_delay_sum += incr
                    else:
                        if fo_s and cap_s:
                            max_fanout = max(max_fanout, int(fo_s))
                            total_net_cap += float(cap_s)
                        cell_delay_sum += incr
                        inst = pin_name.rsplit("/", 1)[0] if "/" in pin_name else pin_name
                        data_cells.append({"inst": inst, "pin": pin_name, "cell_type": cell_type, "incr_ns": incr})
                        if is_hold_delay_cell(cell_type):
                            hold_cells.append({"inst": inst, "cell_type": cell_type, "incr_ns": incr})
                after_net = False
                continue

            if "input external delay" in line and not seen_data_arrival:
                in_data = True
                prev_was_clock_section = False
                after_net = False
                continue

        # Prefer summary clock network delay lines when present; otherwise compute from
        # pin-by-pin full_clock_expanded launch/capture clock pin arrival times.
        if launch_clk_delay is None and launch_clk_pin_time is not None and launch_clk_edge is not None:
            launch_clk_delay = round(launch_clk_pin_time - launch_clk_edge, 6)
        if capture_clk_delay is None and capture_clk_pin_time is not None and capture_clk_edge is not None:
            capture_clk_delay = round(capture_clk_pin_time - capture_clk_edge, 6)
        clock_skew = None
        if launch_clk_delay is not None and capture_clk_delay is not None:
            clock_skew = round(capture_clk_delay - launch_clk_delay, 6)

        paths.append({
            "startpoint": startpoint,
            "start_desc": start_desc,
            "endpoint": endpoint,
            "end_desc": end_desc,
            "path_group": gm.group(1) if gm else "",
            "slack_ns": float(slm.group(1)),
            "status": slm.group(2),
            "data_arrival_ns": float(arm.group(1)) if arm else None,
            "data_required_ns": float(rqm.group(1)) if rqm else None,
            "launch_clk_edge_ns": launch_clk_edge,
            "capture_clk_edge_ns": capture_clk_edge,
            "launch_clk_delay_ns": launch_clk_delay,
            "capture_clk_delay_ns": capture_clk_delay,
            "clock_skew_ns": clock_skew,
            "latch_borrow_ns": latch_borrow_ns,
            "cell_delay_sum_ns": round(cell_delay_sum, 6),
            "wire_delay_sum_ns": round(wire_delay_sum, 6),
            "logic_arc_count": len(data_cells),
            "hold_delay_cell_count": len(hold_cells),
            "hold_delay_sum_ns": round(sum(c["incr_ns"] for c in hold_cells), 6),
            "hold_delay_cells": hold_cells,
            "data_cells": data_cells,
            "max_fanout": max_fanout,
            "total_net_cap": round(total_net_cap, 6),
        })
    return paths


def _norm_ident(s: str) -> str:
    s = s.strip()
    if s.startswith("\\"):
        s = s[1:]
    return s


# Structural Verilog netlist parser (handles flat Yosys/OpenROAD *.nl.v)
_MOD_INPUT_RE = re.compile(r"^\s*input\s+(?:\[[^\]]+\]\s+)?(.+?);\s*$")
_MOD_OUTPUT_RE = re.compile(r"^\s*output\s+(?:\[[^\]]+\]\s+)?(.+?);\s*$")
_ASSIGN_RE = re.compile(r"^\s*assign\s+(\S+)\s*=\s*(\S+)\s*;\s*$")
_INST_START_RE = re.compile(r"^\s*(\S+)\s+(\S+)\s*\(")
_PORT_CONN_RE = re.compile(r"\.([A-Za-z0-9_$]+)\s*\(\s*([^)]*?)\s*\)")

# Conservative output pin heuristic for sg13cmos5l / SRAM macro cells
_OUTPUT_PIN_NAMES = frozenset({"X", "Y", "Q", "Q_N", "QB", "CO", "S", "SUM", "OUT", "A_DOUT", "Z", "ZN"})
_CLOCK_PIN_NAMES = frozenset({"CLK", "CK", "GATE", "G", "A_CLK", "GN", "GATE_N"})
_RESET_PIN_NAMES = frozenset({"RESET_B", "RESET", "SET_B", "SET", "CLR", "PRE", "RN", "SN"})


def _expand_net_expr(expr: str) -> list[str]:
    expr = expr.strip()
    if not expr or expr[0].isdigit() or "'" in expr:
        return []
    if expr.startswith("{") and expr.endswith("}"):
        out: list[str] = []
        for part in expr[1:-1].split(","):
            out.extend(_expand_net_expr(part))
        return out
    return [_norm_ident(expr)]


def _is_output_pin(cell_type: str, pin_name: str) -> bool:
    if pin_name in _OUTPUT_PIN_NAMES:
        return True
    if is_sram_cell(cell_type) and "DOUT" in pin_name:
        return True
    return False


def _is_bus_member_of_port(net: str, ports: set[str]) -> bool:
    if net in ports:
        return True
    base = net.split("[", 1)[0]
    return base in ports


def parse_verilog_netlist(nl_path: Path | str) -> dict[str, Any]:
    """Build directed combinational fan-in graph from a structural gate-level netlist."""
    text = Path(nl_path).read_text(encoding="utf-8", errors="replace")
    # Strip line and block comments cleanly
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)

    inputs: set[str] = set()
    outputs: set[str] = set()
    # Map net_name -> list of driving cell instance names (or "__ASSIGN__:<src>" / "__PI__:<net>")
    net_drivers: dict[str, list[str]] = {}
    # Map inst_name -> {cell_type, inputs: [net,...], outputs: [net,...]}
    cells: dict[str, dict[str, Any]] = {}

    statements = text.split(";")
    for raw_stmt in statements:
        stmt = raw_stmt.strip()
        if not stmt:
            continue
        if stmt.startswith("module ") or stmt.startswith("endmodule") or stmt.startswith("wire ") or stmt.startswith("supply"):
            continue
        if stmt.startswith("input "):
            m = _MOD_INPUT_RE.match(stmt + ";")
            if m:
                for tok in m.group(1).split(","):
                    t = _norm_ident(tok)
                    if t:
                        inputs.add(t)
            continue
        if stmt.startswith("output "):
            m = _MOD_OUTPUT_RE.match(stmt + ";")
            if m:
                for tok in m.group(1).split(","):
                    t = _norm_ident(tok)
                    if t:
                        outputs.add(t)
            continue
        if stmt.startswith("assign "):
            m = _ASSIGN_RE.match(stmt + ";")
            if m:
                dst = _norm_ident(m.group(1))
                for src in _expand_net_expr(m.group(2)):
                    net_drivers.setdefault(dst, []).append(f"__ASSIGN__:{src}")
            continue
        if "(" not in stmt or ")" not in stmt:
            continue
        im = _INST_START_RE.match(stmt)
        if not im:
            continue
        cell_type, inst_name_raw = im.group(1), im.group(2)
        if cell_type in ("reg", "inout", "localparam", "parameter"):
            continue
        inst_name = _norm_ident(inst_name_raw)
        conns = _PORT_CONN_RE.findall(stmt)
        if not conns:
            continue
        in_nets: list[str] = []
        out_nets: list[str] = []
        for pin_name, expr in conns:
            nets = _expand_net_expr(expr)
            if not nets:
                continue
            if _is_output_pin(cell_type, pin_name):
                out_nets.extend(nets)
                for n in nets:
                    net_drivers.setdefault(n, []).append(inst_name)
            elif pin_name not in _CLOCK_PIN_NAMES and pin_name not in _RESET_PIN_NAMES:
                # For latches, GATE/G is excluded as clock, D is included as data input
                in_nets.extend(nets)
        cells[inst_name] = {
            "cell_type": cell_type,
            "inputs": in_nets,
            "outputs": out_nets,
        }

    return {
        "inputs": inputs,
        "outputs": outputs,
        "net_drivers": net_drivers,
        "cells": cells,
    }


def trace_launch_cone(graph: dict[str, Any], inst_name: str, *, max_nodes: int = 100000) -> dict[str, Any]:
    """Backward BFS from a cell instance (or startpoint) to sequential/PI drivers.

    For sequential cells (flop/latch/SRAM), starts at the cell's own instance
    unless explicitly asked to trace through combinational logic.
    Returns exact sets of driver instances and a strict classification:
      - config_latch_only: 100% of drivers are dl* latches (zero df*, zero SRAM, zero PI)
      - mixed_runtime: mixes latch/cfg drivers with df*/SRAM/PI runtime drivers
      - runtime_only: only df*/SRAM/PI drivers (zero latches)
      - empty_or_const: tied constant or untraced
    """
    cells = graph["cells"]
    net_drivers = graph["net_drivers"]
    pi_ports = graph["inputs"]

    key = _norm_ident(inst_name)
    # Strip trailing /pin if passed
    if key not in cells and "/" in key:
        key = key.rsplit("/", 1)[0]

    seq_drivers: dict[str, str] = {}
    pi_drivers: list[str] = []
    truncated = False
    visited_inst: set[str] = set()
    visited_net: set[str] = set()
    q: deque[tuple[str, str]] = deque()

    if key in cells:
        ct = cells[key]["cell_type"]
        if is_flop_cell(ct) or is_latch_cell(ct) or is_sram_cell(ct):
            seq_drivers[key] = ct
        else:
            visited_inst.add(key)
            for n in cells[key]["inputs"]:
                q.append(("net", n))
    elif _is_bus_member_of_port(key, pi_ports):
        pi_drivers.append(key)
    else:
        q.append(("net", key))

    steps = 0
    while q:
        steps += 1
        if steps > max_nodes:
            truncated = True
            break
        kind, node = q.popleft()
        if kind == "net":
            if node in visited_net:
                continue
            visited_net.add(node)
            if _is_bus_member_of_port(node, pi_ports):
                pi_drivers.append(node)
                continue
            for drv in net_drivers.get(node, []):
                if drv.startswith("__ASSIGN__:"):
                    q.append(("net", drv.split(":", 1)[1]))
                else:
                    q.append(("inst", drv))
        else:
            if node in visited_inst or node not in cells:
                continue
            visited_inst.add(node)
            ct = cells[node]["cell_type"]
            if is_flop_cell(ct) or is_latch_cell(ct) or is_sram_cell(ct):
                seq_drivers[node] = ct
            else:
                for n in cells[node]["inputs"]:
                    q.append(("net", n))

    latches = sorted(k for k, v in seq_drivers.items() if is_latch_cell(v))
    flops = sorted(k for k, v in seq_drivers.items() if is_flop_cell(v))
    srams = sorted(k for k, v in seq_drivers.items() if is_sram_cell(v))
    pis = sorted(set(pi_drivers))

    has_latch = bool(latches)
    has_runtime = bool(flops) or bool(srams) or bool(pis)
    if truncated:
        cls = "unknown_truncated"
    elif has_latch and not has_runtime:
        cls = "config_latch_only"
    elif has_latch and has_runtime:
        cls = "mixed_runtime"
    elif has_runtime:
        cls = "runtime_only"
    else:
        cls = "empty_or_const"

    return {
        "classification": cls,
        "latch_count": len(latches),
        "flop_count": len(flops),
        "sram_count": len(srams),
        "pi_count": len(pis),
        "sample_latches": latches[:8],
        "sample_flops": flops[:8],
        "sample_srams": srams[:4],
        "sample_pis": pis[:8],
        "truncated": truncated,
    }


def classify_path_and_gates(path: dict[str, Any], graph: dict[str, Any] | None) -> dict[str, Any]:
    """Classify a full timing path and every gate along its data path using real pin-cone tracing."""
    if graph is None:
        return {
            "path_class": "untraced_no_netlist",
            "settings_only_gate_count": None,
            "total_data_gates": len(path.get("data_cells", [])),
            "gates": [],
        }

    start_cone = trace_launch_cone(graph, path["startpoint"])
    gate_details: list[dict[str, Any]] = []
    n_settings = 0
    n_mixed = 0
    n_runtime = 0
    n_hold = 0
    for gc in path.get("data_cells", []):
        ct = gc["cell_type"]
        cone = trace_launch_cone(graph, gc["inst"])
        gcls = cone["classification"]
        if gcls == "config_latch_only":
            n_settings += 1
        elif gcls == "mixed_runtime":
            n_mixed += 1
        elif gcls == "runtime_only":
            n_runtime += 1
        is_hold = is_hold_delay_cell(ct)
        if is_hold:
            n_hold += 1
        gate_details.append({
            "inst": gc["inst"],
            "cell_type": ct,
            "incr_ns": gc["incr_ns"],
            "cone_class": gcls,
            "is_settings_only": gcls == "config_latch_only",
            "is_hold_delay_cell": is_hold,
            "is_buffer_or_inv": is_buffer_or_inv(ct),
            "latch_count": cone["latch_count"],
            "flop_count": cone["flop_count"],
            "sram_count": cone["sram_count"],
            "pi_count": cone["pi_count"],
        })

    # Path-level label reflects BOTH the startpoint AND every gate in the data path
    scls = start_cone["classification"]
    if scls == "config_latch_only" and n_mixed == 0 and n_runtime == 0:
        pcls = "settings_only_path"
    elif scls == "config_latch_only" and (n_mixed > 0 or n_runtime > 0):
        pcls = "settings_launch_into_mixed_logic"
    elif scls == "mixed_runtime" or n_mixed > 0:
        pcls = "mixed_runtime"
    elif scls == "runtime_only":
        pcls = "runtime_only"
    else:
        pcls = scls

    return {
        "path_class": pcls,
        "startpoint_cone": start_cone,
        "settings_only_gate_count": n_settings,
        "mixed_runtime_gate_count": n_mixed,
        "runtime_only_gate_count": n_runtime,
        "hold_delay_gate_count": n_hold,
        "total_data_gates": len(gate_details),
        "gates": gate_details,
    }


def compare_path_sets(ref_paths: list[dict[str, Any]], pred_paths: list[dict[str, Any]], k: int = 25) -> dict[str, Any]:
    """Compare predicted top-k endpoints and slack ranks against extracted reference."""
    ref_k = ref_paths[:k]
    pred_k = pred_paths[:k]
    ref_eps = {p["endpoint"]: p for p in ref_k}
    pred_eps = {p["endpoint"]: p for p in pred_k}
    overlap = sorted(set(ref_eps) & set(pred_eps))
    recall = (len(overlap) / len(ref_eps)) if ref_eps else None

    ref_slacks = [ref_eps[ep]["slack_ns"] for ep in overlap]
    pred_slacks = [pred_eps[ep]["slack_ns"] for ep in overlap]
    residuals = [pred_eps[ep]["slack_ns"] - ref_eps[ep]["slack_ns"] for ep in overlap]

    worst_ref = ref_k[0]["slack_ns"] if ref_k else None
    worst_pred = pred_k[0]["slack_ns"] if pred_k else None
    worst_err = (worst_pred - worst_ref) if (worst_ref is not None and worst_pred is not None) else None

    return {
        "k": k,
        "ref_count": len(ref_k),
        "pred_count": len(pred_k),
        "overlap_count": len(overlap),
        "top_k_endpoint_recall": recall,
        "worst_ref_slack_ns": worst_ref,
        "worst_pred_slack_ns": worst_pred,
        "worst_slack_error_ns": worst_err,
        "abs_worst_slack_error_ns": abs(worst_err) if worst_err is not None else None,
        "matched_spearman_rho": spearman_rho(ref_slacks, pred_slacks),
        "matched_mean_residual_ns": (sum(residuals) / len(residuals)) if residuals else None,
        "matched_endpoints": overlap,
    }


def write_paths_csv(rows: list[dict[str, Any]], csv_path: Path) -> None:
    cols = [
        "rank", "startpoint", "endpoint", "status", "slack_ns",
        "data_arrival_ns", "data_required_ns", "clock_skew_ns",
        "cell_delay_sum_ns", "wire_delay_sum_ns", "hold_delay_cell_count",
        "hold_delay_sum_ns", "logic_arc_count", "max_fanout", "total_net_cap",
        "path_class", "settings_only_gate_count", "mixed_runtime_gate_count",
        "runtime_only_gate_count", "start_latches", "start_flops", "start_srams", "start_pis",
    ]
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for idx, r in enumerate(rows, start=1):
            cls = r.get("classification", {})
            sc = cls.get("startpoint_cone", {})
            w.writerow({
                "rank": idx,
                "startpoint": r["startpoint"],
                "endpoint": r["endpoint"],
                "status": r["status"],
                "slack_ns": r["slack_ns"],
                "data_arrival_ns": r["data_arrival_ns"],
                "data_required_ns": r["data_required_ns"],
                "clock_skew_ns": r["clock_skew_ns"],
                "cell_delay_sum_ns": r["cell_delay_sum_ns"],
                "wire_delay_sum_ns": r["wire_delay_sum_ns"],
                "hold_delay_cell_count": r["hold_delay_cell_count"],
                "hold_delay_sum_ns": r["hold_delay_sum_ns"],
                "logic_arc_count": r["logic_arc_count"],
                "max_fanout": r["max_fanout"],
                "total_net_cap": r["total_net_cap"],
                "path_class": cls.get("path_class", ""),
                "settings_only_gate_count": cls.get("settings_only_gate_count", ""),
                "mixed_runtime_gate_count": cls.get("mixed_runtime_gate_count", ""),
                "runtime_only_gate_count": cls.get("runtime_only_gate_count", ""),
                "start_latches": sc.get("latch_count", ""),
                "start_flops": sc.get("flop_count", ""),
                "start_srams": sc.get("sram_count", ""),
                "start_pis": sc.get("pi_count", ""),
            })


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extracted-rpt", required=True)
    p.add_argument("--netlist", default=None)
    p.add_argument("--pred-rpt", action="append", default=[], help="name=path pairs")
    p.add_argument("--pr23-rpt", default=None)
    p.add_argument("--out-json", required=True)
    p.add_argument("--out-csv", required=True)
    args = p.parse_args()

    ext_paths = parse_sta_paths(Path(args.extracted_rpt).read_text(encoding="utf-8", errors="replace"))
    graph = parse_verilog_netlist(args.netlist) if args.netlist and Path(args.netlist).is_file() else None
    for ep in ext_paths:
        ep["classification"] = classify_path_and_gates(ep, graph)

    write_paths_csv(ext_paths, Path(args.out_csv))

    comparisons: dict[str, Any] = {}
    for spec in args.pred_rpt:
        name, rpt_p = spec.split("=", 1)
        if Path(rpt_p).is_file():
            pp = parse_sta_paths(Path(rpt_p).read_text(encoding="utf-8", errors="replace"))
            comparisons[name] = compare_path_sets(ext_paths, pp, k=25)

    pr23_info: dict[str, Any] | None = None
    if args.pr23_rpt and Path(args.pr23_rpt).is_file():
        pr23_paths = parse_sta_paths(Path(args.pr23_rpt).read_text(encoding="utf-8", errors="replace"))
        pr23_viol = [p for p in pr23_paths if p["status"] == "VIOLATED"]
        ext_eps = {p["endpoint"] for p in ext_paths[:25]}
        pr23_eps = {p["endpoint"] for p in pr23_viol}
        pr23_info = {
            "total_parsed_paths": len(pr23_paths),
            "violated_count": len(pr23_viol),
            "worst_slack_ns": pr23_paths[0]["slack_ns"] if pr23_paths else None,
            "overlap_with_v110_top25_endpoints": sorted(ext_eps & pr23_eps),
            "overlap_count": len(ext_eps & pr23_eps),
            "violating_paths": pr23_viol,
        }

    out = {
        "extracted_rpt": args.extracted_rpt,
        "netlist_loaded": graph is not None,
        "extracted_path_count": len(ext_paths),
        "class_summary": {
            cls: sum(1 for p in ext_paths if p["classification"]["path_class"] == cls)
            for cls in sorted({p["classification"]["path_class"] for p in ext_paths})
        },
        "hold_delay_summary": {
            "paths_with_hold_cells": sum(1 for p in ext_paths if p["hold_delay_cell_count"] > 0),
            "max_hold_delay_sum_ns": max((p["hold_delay_sum_ns"] for p in ext_paths), default=0.0),
        },
        "comparisons": comparisons,
        "extracted_paths": ext_paths,
        "pr23": pr23_info,
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
