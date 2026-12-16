import subprocess
import xml.etree.ElementTree as ET

import pytest

import current_digital as ci


def write_xml(path, rows):
    suites = ET.Element("testsuites")
    suite = ET.SubElement(suites, "testsuite")
    for module, name, duration, mark in rows:
        case = ET.SubElement(suite, "testcase", classname=module, name=name, sim_time_ns=duration)
        if mark:
            ET.SubElement(case, mark)
    ET.ElementTree(suites).write(path)


def test_case_results_preserve_skipped_failed_missing_and_invalid(tmp_path):
    path = tmp_path / "results.xml"
    write_xml(path, [
        ("m", "ok", "11", None),
        ("m", "skip", "0", "skipped"),
        ("m", "bad", "10", "failure"),
        ("m", "crash", "0", "error"),
        ("m", "empty", "0", None),
        ("m", "nonfinite", "nan", None),
    ])
    assert ci.junit_cases(path, {f"m.{n}" for n in (
        "ok", "skip", "bad", "crash", "empty", "nonfinite", "absent",
    )}) == {
        "m.ok": "PASS", "m.skip": "SKIPPED", "m.bad": "FAIL", "m.crash": "FAIL",
        "m.empty": "INVALID", "m.nonfinite": "INVALID", "m.absent": "NOT RUN",
    }


@pytest.mark.parametrize("name", ["ok", "unknown"])
def test_unexpected_or_duplicate_identity_invalidates_junit(tmp_path, name):
    path = tmp_path / "results.xml"
    write_xml(path, [("m", "ok", "11", None), ("m", name, "11", None)])
    with pytest.raises(ValueError, match="unexpected or duplicate"):
        ci.junit_cases(path, {"m.ok"})


@pytest.mark.parametrize("mark,code,expected", [
    (None, 0, "PASS"),
    ("skipped", 0, "FAIL"),
    ("failure", 2, "FAIL"),
    ("no-xml", 0, "ERROR"),
    ("no-xml", 124, "TIMEOUT/TERMINATED"),
    ("malformed", 0, "ERROR"),
    (None, 2, "ERROR"),
])
def test_process_and_junit_must_both_succeed(tmp_path, monkeypatch, mark, code, expected):
    monkeypatch.setenv("RX_EVENT_FENCE_UNIT", "0")
    monkeypatch.setenv("COCOTB_TEST_FILTER", ".*anything")
    monkeypatch.setenv("COMPILE_ARGS", "bad-option")
    monkeypatch.setenv("EXTRA_VERILOG_SOURCES", "/not-the-checked-out-design.v")
    monkeypatch.setenv("PYTHONOPTIMIZE", "1")

    out = tmp_path / "receipt"
    def fake_run(cmd, env, **_):
        assert "RX_EVENT_FENCE_UNIT" not in env
        assert "COCOTB_TEST_FILTER" not in env
        assert "EXTRA_VERILOG_SOURCES" not in env
        assert "COMPILE_ARGS" not in env
        assert "PYTHONOPTIMIZE" not in env
        assert "RX_EVENT_FENCE_UNIT=0" in cmd
        assert env["TRW_CI_EXPECT_FENCE"] == "0"
        if mark == "malformed":
            (out / "results.xml").write_text("<broken>")
        elif mark != "no-xml":
            write_xml(out / "results.xml", [("m", "ok", "1", mark)])
        return subprocess.CompletedProcess(cmd, code)

    monkeypatch.setattr(ci.subprocess, "run", fake_run)
    lane = ci.Lane("chip", (("m", ("ok",)),), (-1, 0))
    assert ci.run_lane(lane, "icarus", out, sealed=True)["status"] == expected


def test_stock_build_does_not_override_selectors(tmp_path):
    cmd = ci.make_command(ci.LANES["default-and-p1"], "verilator", tmp_path)
    assert not any(v.startswith(("RX_EXTRA_SLOT_UNIT=", "RX_EVENT_FENCE_UNIT=")) for v in cmd)
    assert "COCOTB_TEST_FILTER=" in cmd
    assert "WAVES=0" in cmd


def test_p2_and_p6_have_paired_selector_configs():
    assert ci.LANES["p2-and-p6-off"].selectors == (-1, -1)
    assert ci.LANES["p2-on"].selectors == (1, -1)
    assert ci.LANES["p6-on"].selectors == (-1, 0)
    assert set(ci.LANES["p2-and-p6-off"].tests) == {ci.ELAB, ci.P2, ci.P6}


def test_commit_attestation_rejects_mismatch_and_dirty_checkout(monkeypatch):
    sha = "a" * 40
    def fake_git(cmd, **_):
        return sha if cmd[1] == "rev-parse" else " M src/trw_chip.v"
    monkeypatch.setattr(ci.subprocess, "check_output", fake_git)
    with pytest.raises(ValueError, match="does not match"):
        ci.check_checkout("b" * 40)
    with pytest.raises(ValueError, match="not clean"):
        ci.check_checkout(sha)
