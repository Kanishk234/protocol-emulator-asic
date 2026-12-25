"""End-to-end integration tests for admission + periodic_math + witness + TEG + CLI."""
import json
from pathlib import Path
import sys

import pytest

import tripc
from tripc.__main__ import main as tripc_main
from tripc.admission import analyze_admission
from tripc.admission_witness import verify_witness
from tripc.compiler import required_delivery_ports
from tripc.throughput_graph import analyze_throughput


def test_gcd_fastpath_overrun_and_no_overrun_via_admission():
    image, _ = tripc.compile_text("program big\nconnect L0.I0 <- HOST_IN\n")
    # base_period = 10007 * 10009 = 100_160_063 > default max_cycle=100_000
    overrun_sched = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 10007,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 10009, "service_phase": 1}},
    }
    res = analyze_admission(image, overrun_sched)
    assert res["classification"] == "violation"
    assert res["sustainable_verdict"] == "periodic_overrun"
    assert res["properties_derived"]["analysis_method"] == "periodic_math.v1"
    assert res["witness"]["kind"] == "gcd_certificate"
    assert res["witness_verified"] is True
    assert res["producer_stats"]["offers"] is None  # no fabricated sim counts
    assert res["conservation_ok"] is None
    assert "No phase shift resolves" in res["diagnostics"][0]["remediation"]
    assert verify_witness(image, overrun_sched, res["witness"])["valid"] is True

    # Strictly faster service (P_a > P_c) -> instant no_overrun proof
    safe_sched = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 10009,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 10007, "service_phase": 0}},
    }
    res_safe = analyze_admission(image, safe_sched)
    assert res_safe["classification"] == "conditional_pass"
    assert res_safe["sustainable_verdict"] == "periodic_proven_no_overrun"
    assert res_safe["witness"]["kind"] == "gcd_certificate"
    assert res_safe["witness_verified"] is True
    assert verify_witness(image, safe_sched, res_safe["witness"])["valid"] is True


def test_witness_roundtrip_periodic_and_bounded():
    source = (
        "program mixed\n"
        "connect L0.I0 <- HOST_IN require_delivery\n"
        "connect L1.I0 <- HOST_IN tap\n"
    )
    image, _ = tripc.compile_text(source)
    req = required_delivery_ports(source)

    safe_sched = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 3,
        "arrival_phase": 0,
        "consumers": {
            "L0.I0": {"service_period": 3, "service_phase": 1},
            "L1.I0": {"service_period": 4, "service_phase": 0},
        },
    }
    res_safe = analyze_admission(image, safe_sched, required_ports=req)
    assert res_safe["classification"] == "conditional_pass"
    assert res_safe["tap_loss_observed"] is True
    assert res_safe["witness"]["kind"] == "periodic_orbit"
    assert verify_witness(image, safe_sched, res_safe["witness"])["valid"] is True

    bad_sched = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 3,
        "arrival_phase": 0,
        "consumers": {
            "L0.I0": {"service_period": 3, "service_phase": 0},
            "L1.I0": {"service_period": 3, "service_phase": 1},
        },
    }
    res_bad = analyze_admission(image, bad_sched, required_ports=req)
    assert res_bad["classification"] == "violation"
    assert res_bad["witness"]["kind"] == "counterexample_trace"
    assert verify_witness(image, bad_sched, res_bad["witness"])["valid"] is True

    # Bounded trace rejection witness
    bt_sched = {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 10,
        "offers": [[0, 0, 0xA1], [4, 0, 0xB2]],
        "consumers": {
            "L0.I0": {"take_edges": [1, 5]},
            "L1.I0": {"take_edges": [3, 7]},
        },
    }
    res_bt_ok = analyze_admission(image, bt_sched, required_ports=req)
    assert res_bt_ok["classification"] == "conditional_pass"
    assert res_bt_ok["sustainable_verdict"] == "finite_trace_only"
    assert "witness" not in res_bt_ok

    # Rejecting bounded_trace (3-tuple offers) emits a verifiable counterexample_trace witness.
    bt_rej_offers = {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 10,
        "offers": [[0, 0, 0xA1], [4, 0, 0xB2]],
        "consumers": {
            "L0.I0": {"take_edges": [4, 7]},
            "L1.I0": {"take_edges": [1, 5]},
        },
    }
    res_bt_rej = analyze_admission(image, bt_rej_offers, required_ports=req)
    assert res_bt_rej["classification"] == "violation"
    assert res_bt_rej["witness"]["kind"] == "counterexample_trace"
    assert verify_witness(image, bt_rej_offers, res_bt_rej["witness"])["valid"] is True

    # Rejecting bounded_trace (burst dict) emits a verifiable counterexample_trace witness.
    bt_rej_burst = {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 20,
        "burst": {
            "burst_len": 3,
            "intra_gap": 1,
            "inter_gap": 10,
            "phase": 0,
            "repeat_count": 1,
            "arrival_tags": [0],
        },
        "consumers": {
            "L0.I0": {"service_period": 2, "service_phase": 1},
            "L1.I0": {"service_period": 2, "service_phase": 1},
        },
    }
    res_burst_rej = analyze_admission(image, bt_rej_burst, required_ports=req)
    assert res_burst_rej["classification"] == "violation"
    assert res_burst_rej["witness"]["kind"] == "counterexample_trace"
    assert verify_witness(image, bt_rej_burst, res_burst_rej["witness"])["valid"] is True


def test_gcd_fallback_when_max_cycle_reached_and_pa1_remediation():
    image, _ = tripc.compile_text("program p1\nconnect L0.I0 <- HOST_IN\n")
    sched_safe = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 4,
        "arrival_phase": 2,
        "max_cycle": 4,
        "consumers": {"L0.I0": {"service_period": 4, "service_phase": 0}},
    }
    res_safe = analyze_admission(image, sched_safe)
    assert res_safe["classification"] == "conditional_pass"
    assert res_safe["properties_derived"]["analysis_method"] == "periodic_math.v1"
    assert res_safe["witness_verified"] is True

    sched_pa1 = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 1,
        "arrival_phase": 0,
        "max_cycle": 1,
        "consumers": {"L0.I0": {"service_period": 1, "service_phase": 0}},
    }
    res_pa1 = analyze_admission(image, sched_pa1)
    assert res_pa1["classification"] == "violation"
    assert "II_min = 2" in res_pa1["diagnostics"][0]["remediation"]
    assert "reducing service_period" in res_pa1["diagnostics"][0]["remediation"]
    assert res_pa1["witness_verified"] is True


def test_standalone_tap_rate_attached():
    image, _ = tripc.compile_text("program taponly\nconnect L0.I0 <- HOST_IN tap\n")
    sched = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 2,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 0}},
    }
    res = analyze_admission(image, sched)
    assert res["classification"] == "conditional_pass"
    assert res["tap_loss_observed"] is True
    assert "standalone_tap_rate" in res["properties_derived"]
    assert res["properties_derived"]["standalone_tap_rate"]["will_saturate"] is True


def test_cli_admission_and_throughput_flags(tmp_path, monkeypatch, capsys):
    prog = tmp_path / "fwd.trw"
    prog.write_text(
        "program fwd\n"
        "connect L0.I0 <- HOST_IN require_delivery\n"
        "connect HOST_OUT <- L0.O0\n"
        "lane L0:\n"
        "    slot urgent: do MOV O0 <- I0, deq\n"
    )
    sched_ok = tmp_path / "ok.json"
    sched_ok.write_text(json.dumps({
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 4,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 1}},
    }))
    out_json = tmp_path / "adm.json"
    monkeypatch.setattr(sys, "argv", [
        "tripc", str(prog),
        "--admission-schedule", str(sched_ok),
        "--admission-results", str(out_json),
        "--throughput-graph",
    ])
    assert tripc_main() == 0
    stdout = capsys.readouterr().out
    assert "# Admission report: HOST_IN (periodic)" in stdout
    assert "## Asymptotic throughput graph (TEG/HSDF)" in stdout
    saved = json.loads(out_json.read_text())
    assert saved["classification"] == "conditional_pass"
    assert saved["properties_derived"]["required_ports"] == ["L0.I0"]

    # Violating schedule exits 2
    sched_bad = tmp_path / "bad.json"
    sched_bad.write_text(json.dumps({
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 3,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 0}},
    }))
    monkeypatch.setattr(sys, "argv", [
        "tripc", str(prog), "--admission-schedule", str(sched_bad),
    ])
    assert tripc_main() == 2

    # Deadlock ring exits 2 on --throughput-graph
    ring = tmp_path / "ring.trw"
    ring.write_text(
        "program ring\n"
        "connect L0.I0 <- L1.O1\n"
        "connect L1.I0 <- L0.O1\n"
        "lane L0:\n"
        "    slot urgent: do MOV O1 <- I0, deq\n"
        "lane L1:\n"
        "    slot urgent: do MOV O1 <- I0, deq\n"
    )
    monkeypatch.setattr(sys, "argv", ["tripc", str(ring), "--throughput-graph"])
    assert tripc_main() == 2


def test_real_firmware_programs_return_honest_unsupported_on_teg():
    programs_dir = Path(__file__).resolve().parents[3] / "programs"
    for name in ("uart.trw", "uart_bridge_capture.trw", "i2c_target_eeprom.trw", "spi_target.trw"):
        image, _ = tripc.compile_file(programs_dir / name)
        res = analyze_throughput(image)
        assert res["status"] == "unsupported", (name, res)
        assert res["phase_aligned_zero_loss_proven"] is False
