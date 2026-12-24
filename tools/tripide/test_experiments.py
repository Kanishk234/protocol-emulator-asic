"""Keep the editor's saved scenarios tied to the actual model and firmware."""

import json

import pytest

from tripc import TrwError
from tripide.experiments import EXAMPLES, preset, run
from tripsim.isa import TAG_DATA, TAG_ERR


@pytest.mark.parametrize("name", EXAMPLES)
def test_preset_replays_from_saved_session(name):
    result = run(json.loads(json.dumps(preset(name))))
    assert result["checks"] and all(check["pass"] for check in result["checks"])
    assert result["edges"] and "$enddefinitions" in result["vcd"]


def test_uart_stop_error_does_not_echo_and_reports_host_error():
    result = run(preset("uart") | {"fault": True})
    assert result["checks"][0]["observed"] == [(0x55, True), (0x3C, True)]
    assert [token["tag"] for token in result["tokens"]] == [TAG_DATA, TAG_ERR, TAG_DATA]


def test_compiler_uses_edited_text_and_experiment_parameter():
    session = preset("uart")
    original = run(session, simulate=False)
    faster = run(session | {"parameter": 460800}, simulate=False)
    assert faster["image"]["pin_regs"] != original["image"]["pin_regs"]
    with pytest.raises(TrwError, match=r"uart_bridge_capture\.trw:\d+"):
        run(session | {"source": session["source"] + "\ninvalid directive\n"}, simulate=False)


def test_sandbox_compiles_custom_program_and_checks_host_and_pin_trace():
    session = preset("sandbox") | {
        "source": """program host_echo
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot: when I0 is DATA do MOV O0 <- I0, deq
""",
        "stimulus": "0 ui 0x01\n4 host DATA 0x55\n20 ui 0x00",
        "watch": "ui0",
        "expected": "DATA 0x55",
    }
    result = run(json.loads(json.dumps(session)))
    assert result["passed"]
    assert result["checks"][0]["observed"] == [(TAG_DATA, 0x55)]
    assert result["signals"] == ["ui0"]
    assert result["edges"] == [(20, 0, 1), (420, 0, 0)]
    assert not run(session | {"expected": "DATA 0x54"})["passed"]
    with pytest.raises(ValueError, match="Stimulus line 1"):
        run(session | {"stimulus": "100 ui 0"})
    assert "image" in run(session | {"stimulus": "invalid"}, simulate=False)


def test_sandbox_open_drain_release_is_visible_on_same_sample():
    session = preset("sandbox") | {
        "source": """program release_pad
pin U0: pin_a=uio0 od=true idle=1 txmode=level
own uio0 U0
connect L0.I0 <- HOST_IN
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do MOV O0 <- I0, deq
""",
        "stimulus": "0 host DATA 0\n30 host DATA 1",
        "watch": "uio0 uio_oe0",
    }
    edges = run(session)["edges"]
    assert edges[-2:] == [(700, 0, 1), (700, 1, 0)]


def test_i2c_timeout_keeps_trace_and_fails(monkeypatch):
    from tripide import experiments

    monkeypatch.setattr(experiments, "LIMIT", 50)
    result = run(preset("i2c"))
    assert not result["passed"]
    assert result["warnings"] == ["I²C peer did not finish within 50 clocks."]
    assert result["end_ns"] == 1000
    assert result["edges"] and "$enddefinitions" in result["vcd"]


def test_worker_returns_errors_and_accepts_followup_run():
    from tripide.__main__ import run_request

    session = preset("sandbox")
    bad = session | {"source": "program calculation\nconst INVALID = 1 / 0\n"}
    result = run_request(bad, simulate=False)
    assert "Cannot evaluate firmware expression" in result["error"]
    assert run_request(session)["passed"]


def test_concurrent_demo_uses_fpga_firmware_and_changes_i2c_period():
    from host.partners import build_together

    session = preset("together")
    baseline = run(session)
    slower = run(session | {"parameter": 250})
    assert baseline["image"] == build_together(PERIOD=130, BAUD=115200)
    assert baseline["passed"] and slower["passed"]
    assert baseline["checks"][0]["observed"] == {"text": "tripwire", "valid frames": True}

    def span(result, name):
        index = result["signals"].index(name)
        edges = [time for time, signal, _ in result["edges"] if signal == index]
        return edges[-1] - edges[0]

    assert span(slower, "scl") > span(baseline, "scl")
    assert span(slower, "uart_tx") == span(baseline, "uart_tx")


def test_concurrent_demo_rejects_nonoverlapping_wire_activity(monkeypatch):
    from protomodels import uart

    encode = uart.encode
    monkeypatch.setattr(uart, "encode", lambda *args: [1] * 20_000 + encode(*args))
    result = run(preset("together"))
    assert not result["passed"]
    assert all(check["pass"] for check in result["checks"][:-1])
    assert result["checks"][-1]["observed"] is False
