"""Local unit tests (+ negative controls) for Issue #32 analysis scripts."""
from __future__ import annotations

import csv
import math
from pathlib import Path
import sys

import pytest

_THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_THIS_DIR))

from audit_paths import (
    classify_path_and_gates,
    compare_path_sets,
    parse_sta_paths,
    parse_verilog_netlist,
    trace_launch_cone,
)
from run_issue32_ci import _collect_slow_libs, convert_wire_rc_for_openroad, parse_report_units
from spef_rc_fit import analyze_spef_vs_odb, parse_spef, spearman_rho, stratified_split


def test_spef_unit_scaling_and_coupling_sep(tmp_path: Path) -> None:
    spef = tmp_path / "sample.spef"
    spef.write_text(
        """*SPEF "IEEE 1481-1999"
*R_UNIT 1 KOHM
*C_UNIT 1 PF
*T_UNIT 1 NS
*NAME_MAP
*1 u_chip/sig_a
*2 u_chip/clk
*D_NET *1 0.015
*CONN
*I u1:Q O
*I u2:A I
*CAP
1 u1:Q 0.005
2 u2:A 0.004
3 u1:Q u_other:A 0.006
*RES
1 u1:Q u2:A 0.025
*END
""",
        encoding="utf-8",
    )
    res = parse_spef(spef)
    assert res["raw_units"]["R"] == "1 KOHM"
    assert res["raw_units"]["C"] == "1 PF"
    net = res["nets"]["u_chip/sig_a"]
    assert math.isclose(net["r_total_ohm"], 25.0, rel_tol=1e-9)
    assert math.isclose(net["cg_ff"], 9.0, rel_tol=1e-9)
    assert math.isclose(net["cc_ff"], 6.0, rel_tol=1e-9)
    assert math.isclose(net["c_total_ff"], 15.0, rel_tol=1e-9)
    assert math.isclose(net["c_half_cc_ff"], 12.0, rel_tol=1e-9)


def test_spef_missing_units_fails(tmp_path: Path) -> None:
    bad = tmp_path / "bad.spef"
    bad.write_text("*D_NET foo 1.0\n*END\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing"):
        parse_spef(bad)


def test_spearman_rho_and_ties_and_negative_control() -> None:
    assert math.isclose(spearman_rho([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
    assert math.isclose(spearman_rho([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
    tied = spearman_rho([1, 2, 2, 4], [1, 3, 2, 4])
    assert tied is not None and 0.8 < tied < 1.0


def test_stratified_split_deterministic_no_leakage() -> None:
    recs = [
        {"key": f"n{i}", "dom_layer": "Metal2" if i % 2 == 0 else "Metal3",
         "routed_len_um": float(i + 1) * 2.0, "fanout": (i % 4) + 1}
        for i in range(40)
    ]
    tr1, te1 = stratified_split(recs, holdout_frac=0.2, seed=42)
    tr2, te2 = stratified_split(recs, holdout_frac=0.2, seed=42)
    assert [r["key"] for r in tr1] == [r["key"] for r in tr2]
    assert [r["key"] for r in te1] == [r["key"] for r in te2]
    assert not ({r["key"] for r in tr1} & {r["key"] for r in te1})
    assert len(tr1) + len(te1) == len(recs)


def test_analyze_spef_vs_odb_end_to_end(tmp_path: Path) -> None:
    spef_lines = [
        '*SPEF "IEEE 1481-1999"',
        "*R_UNIT 1 OHM",
        "*C_UNIT 1 FF",
        "*T_UNIT 1 NS",
    ]
    csv_rows = []
    for i in range(25):
        L = 10.0 + i * 2.0
        # Exact linear R=2.0 Ohm/um, Cg=0.15 fF/um, Cc=0.05 fF/um
        spef_lines += [
            f"*D_NET net_{i} {L * 0.20:.6f}",
            "*CAP",
            f"1 n:a {L * 0.15:.6f}",
            f"2 n:a o:b {L * 0.05:.6f}",
            "*RES",
            f"1 n:a n:b {L * 2.0:.6f}",
            "*END",
        ]
        csv_rows.append([f"net_{i}", "SIGNAL", "0", "2", f"{L * 0.8:.4f}", f"{L:.4f}", "Metal2", "2", '{"Metal2":1.0}'])
    sp = tmp_path / "t.spef"
    sp.write_text("\n".join(spef_lines) + "\n", encoding="utf-8")
    cp = tmp_path / "w.csv"
    with cp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["net_name", "sig_type", "is_clock", "fanout", "hpwl_um", "routed_len_um", "dom_layer", "via_count", "layers_json"])
        w.writerows(csv_rows)

    res = analyze_spef_vs_odb(sp, cp)
    fit = res["signal_fits"]["c_total_ff"]
    assert math.isclose(fit["unweighted_median"]["r_ohm_per_um"], 2.0, rel_tol=1e-4)
    assert math.isclose(fit["unweighted_median"]["c_ff_per_um"], 0.20, rel_tol=1e-4)
    assert fit["gate_10pct_median_median_model"] is True
    assert res["join_stats"]["joined_nets"] == 25


def test_parse_report_units_and_conversion() -> None:
    txt = """ time 1ns
 capacitance 1pF
 resistance 1kohm
 voltage 1v
 current 1mA
 power 1nW
 distance 1um
"""
    u = parse_report_units(txt)
    assert math.isclose(u["ohm_per_r_unit"], 1000.0)
    assert math.isclose(u["ff_per_c_unit"], 1000.0)
    assert math.isclose(u["um_per_d_unit"], 1.0)
    r, c = convert_wire_rc_for_openroad(2.5, 0.20, u)
    assert math.isclose(r, 0.0025)
    assert math.isclose(c, 0.0002)


def test_parse_sta_paths_and_hold_cells() -> None:
    rpt = """
Startpoint: u_cfg_latch_0 (positive level-sensitive latch clocked by clk)
Endpoint: u_runtime_ff_0 (rising edge-triggered flip-flop clocked by clk)
Path Group: clk
Path Type: max

Fanout     Cap    Slew   Delay    Time   Description
---------------------------------------------------------------------
                  0.000   0.000   0.000   clock clk (rise edge)
                          1.000   1.000   clock network delay (propagated)
                  0.020   0.200   1.200 ^ u_cfg_latch_0/Q (sg13cmos5l_dlhq_1)
     2      0.015                         n_cfg (net)
                  0.025   0.050   1.250 ^ u_dly/A (sg13cmos5l_dlygate4sd3_1)
                  0.030   0.350   1.600 ^ u_dly/X (sg13cmos5l_dlygate4sd3_1)
     1      0.005                         n_dly (net)
                  0.031   0.010   1.610 ^ u_runtime_ff_0/D (sg13cmos5l_dfrbpq_1)
                                  1.610   data arrival time

                  0.000  20.000  20.000   clock clk (rise edge)
                          1.050  21.050   clock network delay (propagated)
                                 20.900   data required time
---------------------------------------------------------------------
                                 19.290   slack (MET)
"""
    paths = parse_sta_paths(rpt)
    assert len(paths) == 1
    p = paths[0]
    assert p["startpoint"] == "u_cfg_latch_0"
    assert p["endpoint"] == "u_runtime_ff_0"
    assert math.isclose(p["slack_ns"], 19.290)
    assert p["hold_delay_cell_count"] == 1
    assert math.isclose(p["hold_delay_sum_ns"], 0.350)
    assert math.isclose(p["wire_delay_sum_ns"], 0.060)
    assert math.isclose(p["clock_skew_ns"], 0.050, abs_tol=1e-6)


def test_verilog_pin_cone_settings_vs_mixed_negative_control(tmp_path: Path) -> None:
    nl = tmp_path / "toy.nl.v"
    nl.write_text(
        """module toy(clk, ui_in, y);
  input clk;
  input ui_in;
  output y;
  wire cfg_q, rt_q, n_pure, n_cfg_fake_name;
  sg13cmos5l_dlhq_1 u_cfg_latch (.GATE(clk), .D(ui_in), .Q(cfg_q));
  sg13cmos5l_dfrbpq_1 u_rt_ff (.CLK(clk), .D(ui_in), .Q(rt_q));
  sg13cmos5l_buf_2 u_cfg_only_buf (.A(cfg_q), .X(n_pure));
  sg13cmos5l_and2_1 u_cfg_deceptive_name (.A(cfg_q), .B(rt_q), .X(n_cfg_fake_name));
  assign y = n_cfg_fake_name;
endmodule
""",
        encoding="utf-8",
    )
    g = parse_verilog_netlist(nl)
    c_pure = trace_launch_cone(g, "u_cfg_only_buf")
    assert c_pure["classification"] == "config_latch_only"
    assert c_pure["latch_count"] == 1 and c_pure["flop_count"] == 0

    # Negative control: name says "cfg", but fan-in mixes latch + flop!
    c_mix = trace_launch_cone(g, "u_cfg_deceptive_name")
    assert c_mix["classification"] == "mixed_runtime"
    assert c_mix["latch_count"] == 1 and c_mix["flop_count"] == 1

    path = {
        "startpoint": "u_cfg_latch",
        "data_cells": [
            {"inst": "u_cfg_only_buf", "cell_type": "sg13cmos5l_buf_2", "incr_ns": 0.1},
            {"inst": "u_cfg_deceptive_name", "cell_type": "sg13cmos5l_and2_1", "incr_ns": 0.2},
        ],
    }
    cls = classify_path_and_gates(path, g)
    assert cls["path_class"] == "settings_launch_into_mixed_logic"
    assert cls["settings_only_gate_count"] == 1
    assert cls["mixed_runtime_gate_count"] == 1


def test_compare_path_sets_recall() -> None:
    ref = [{"endpoint": f"e{i}", "slack_ns": float(i)} for i in range(4)]
    pred = [{"endpoint": "e0", "slack_ns": 0.5}, {"endpoint": "e1", "slack_ns": 1.5}, {"endpoint": "x", "slack_ns": 2.0}]
    cmp = compare_path_sets(ref, pred, k=4)
    assert cmp["overlap_count"] == 2
    assert math.isclose(cmp["top_k_endpoint_recall"], 0.5)
    assert math.isclose(cmp["worst_slack_error_ns"], 0.5)


def test_collect_slow_libs_requires_stdcell(tmp_path: Path) -> None:
    macro_lib = tmp_path / "sram_slow_1p08V_125C.lib"
    std_lib = tmp_path / "sg13cmos5l_stdcell_slow_1p08V_125C.lib"
    macro_lib.write_text("", encoding="utf-8")
    std_lib.write_text("", encoding="utf-8")

    cfg_missing = {"MACROS": {"m": {"lib": {"*_slow_*": [str(macro_lib)]}}}}
    with pytest.raises(ValueError, match="stdcell"):
        _collect_slow_libs(cfg_missing, tmp_path, tmp_path)

    cfg_ok = {
        "CELL_LIBS": {"*_slow_1p08V_125C": [str(std_lib)]},
        "MACROS": {"m": {"lib": {"*_slow_*": [str(macro_lib)]}}},
    }
    libs = _collect_slow_libs(cfg_ok, tmp_path, tmp_path)
    assert std_lib in libs and macro_lib in libs


def test_dlygate_is_not_classified_as_latch(tmp_path: Path) -> None:
    nl = tmp_path / "hold_neg.nl.v"
    nl.write_text(
        """module hold_neg(clk, d, y);
  input clk;
  input d;
  output y;
  wire q, hq;
  sg13cmos5l_dfrbpq_1 u_ff (.CLK(clk), .D(d), .Q(q));
  sg13cmos5l_dlygate4sd3_1 hold1 (.A(q), .X(hq));
  assign y = hq;
endmodule
""",
        encoding="utf-8",
    )
    g = parse_verilog_netlist(nl)
    c = trace_launch_cone(g, "hold1")
    assert c["classification"] == "runtime_only"
    assert c["latch_count"] == 0 and c["flop_count"] == 1


def test_parse_sta_paths_full_clock_expanded_skew() -> None:
    rpt = """
Startpoint: u_latch (positive level-sensitive latch clocked by clk)
Endpoint: u_ff (rising edge-triggered flip-flop clocked by clk)
Path Group: clk
Path Type: max

Fanout         Cap        Slew       Delay        Time   Description
---------------------------------------------------------------------------------------------
                                  0.000000    0.000000   clock clk (rise edge)
                                  0.000000    0.000000   clock source latency
     4    0.208679    0.338750    0.272679    0.272679 ^ clk (in)
                                                         clk (net)
                      0.057599    1.181009    1.453688 ^ u_latch/GATE (sg13cmos5l_dlhq_1)
                      0.120590    0.000000    1.453688 ^ u_latch/D (sg13cmos5l_dlhq_1)
     1    0.008411    0.068177    0.374512    1.828200 ^ u_latch/Q (sg13cmos5l_dlhq_1)
                                                         n_q (net)
                      0.056232    0.000176    1.828376 ^ u_ff/D (sg13cmos5l_dfrbpq_1)
                                              1.828376   data arrival time

                                 20.000000   20.000000   clock clk (rise edge)
                                  0.000000   20.000000   clock source latency
     4    0.208679    0.338750    0.246555   20.246555 ^ clk (in)
                                                         clk (net)
                      0.050000    1.500000   21.746555 ^ u_ff/CLK (sg13cmos5l_dfrbpq_1)
                                             21.400000   data required time
---------------------------------------------------------------------------------------------
                                             19.571624   slack (MET)
"""
    p = parse_sta_paths(rpt)[0]
    assert math.isclose(p["launch_clk_delay_ns"], 1.453688, abs_tol=1e-6)
    assert math.isclose(p["capture_clk_delay_ns"], 1.746555, abs_tol=1e-6)
    assert math.isclose(p["clock_skew_ns"], 0.292867, abs_tol=1e-6)
