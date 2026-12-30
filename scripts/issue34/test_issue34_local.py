"""Offline unit tests for Issue #34 60 MHz candidate config & frontier parser."""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts/issue34"))

from parse_frontier import parse_top_paths  # noqa: E402


def test_candidates_schema_offline(tmp_path: pathlib.Path):
    out = tmp_path / "schema.json"
    p = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts/issue34/validate_schema.py"),
            "--candidates",
            str(REPO_ROOT / "scripts/issue34/candidates.json"),
            "--base-config",
            str(REPO_ROOT / "src/config.json"),
            "--output",
            str(out),
            "--offline",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p.returncode == 0, p.stderr + p.stdout
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["errors"] == []
    assert set(data["candidates"]) == {"c1_margins", "c2_layers_rc"}


def test_info_yaml_has_clock_hz():
    txt = (REPO_ROOT / "info.yaml").read_text(encoding="utf-8")
    assert len(re.findall(r"clock_hz:\s*\d+", txt)) == 1


def test_layers_rc_uses_pr49_calibrated_values():
    spec = json.loads((REPO_ROOT / "scripts/issue34/candidates.json").read_text(encoding="utf-8"))
    c1 = spec["candidates"]["c1_margins"]["config_override"]
    c2 = spec["candidates"]["c2_layers_rc"]["config_override"]
    assert "LAYERS_RC" not in c1
    rc = c2["LAYERS_RC"]["*"]
    assert set(rc) == {"Metal2", "Metal3", "Metal4"}
    for layer in ("Metal2", "Metal3", "Metal4"):
        assert 5.1e-4 <= rc[layer]["res"] <= 5.25e-4  # kOhm/um
        assert 1.3e-4 <= rc[layer]["cap"] <= 1.5e-4   # pF/um
    # C2 differs from C1 strictly by LAYERS_RC (clean A/B attribution).
    assert {k: v for k, v in c2.items() if k != "LAYERS_RC"} == c1


def test_parse_top_paths_counts_hold_delaybuf_and_latch():
    sample = """\
Startpoint: u_chip.u_sram.sram (rising edge-triggered flip-flop clocked by clk)
Endpoint: _52836_ (rising edge-triggered flip-flop clocked by clk)
Path Group: clk
Path Type: max

Fanout         Cap        Slew       Delay        Time   Description
---------------------------------------------------------------------------------------------
     1    0.008508    0.028793    0.107352    1.836676 ^ delaybuf_7_clk/X (sg13cmos5l_buf_8)
     1    0.037301    0.114507    6.660243    8.497542 ^ u_chip.u_sram.sram/A_DOUT[13] (RM_IHPSG13_1P_512x16_c2_bm_bist)
     1    0.003389    0.059009    0.640650   18.998001 ^ hold9516/X (sg13cmos5l_dlygate4sd3_1)
     1    0.002261    0.055901    0.624544   19.689194 v hold9517/X (sg13cmos5l_dlygate4sd3_1)
                                             19.689285   data arrival time
                                             21.168844   data required time
                                              1.479560   slack (MET)
"""
    rows = parse_top_paths(sample, 20.0)
    assert len(rows) == 1
    r = rows[0]
    assert r["slack_ns"] == pytest.approx(1.47956)
    assert r["sram_ck2q_ns"] == pytest.approx(6.6602, abs=1e-3)
    assert r["hold_cell_count"] == 2
    assert r["hold_cell_ns"] == pytest.approx(1.2652, abs=1e-3)
    assert r["clk_delaybuf_ns"] == pytest.approx(0.1074, abs=1e-3)
    assert r["touches_cfg_latch"] is False
