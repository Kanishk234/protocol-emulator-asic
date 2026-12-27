"""Phase 1 gate-level / SDF / activity workload suite (reuses test_internal/chip/test_l3.py).

Uses cocotb 2.0.1 conventions (`unit="ns"`, single-test execution via COCOTB_TEST_FILTER).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge
from cocotb.utils import get_sim_time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "test_internal" / "chip"))
import test_l3 as protocol_cases  # noqa: E402
from chiplib import Wire, load, start  # noqa: E402
from protomodels import uart  # noqa: E402

WINDOW_OUT = Path(os.environ.get("PHASE1_WINDOW_JSON", "phase1_windows.json"))


def _record_window(name: str, start_ns: float, end_ns: float, delivered_bytes: int, note: str) -> None:
    data = {}
    if WINDOW_OUT.exists():
        data = json.loads(WINDOW_OUT.read_text(encoding="utf-8"))
    data[name] = {
        "start_ns": int(start_ns),
        "end_ns": int(end_ns),
        "duration_ns": int(end_ns - start_ns),
        "delivered_bytes": delivered_bytes,
        "note": note,
    }
    WINDOW_OUT.parent.mkdir(parents=True, exist_ok=True)
    WINDOW_OUT.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


@cocotb.test()
async def test_idle_clocked(dut):
    """Post-reset clocked idle baseline (start_high=False -> rising edges at 10,30,50,... ns)."""
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start(start_high=False))
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.ui_drv.value = 0x10  # CS_n high
    dut.loop0.value = 0
    dut.uio_in.value = 0
    for _ in range(10):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    for _ in range(5):
        await RisingEdge(dut.clk)
    t0 = get_sim_time(unit="ns")
    for _ in range(200):
        await RisingEdge(dut.clk)
    t1 = get_sim_time(unit="ns")
    for sig_name in ("uo_out", "uio_out", "uio_oe"):
        val = str(getattr(dut, sig_name).value)
        assert "x" not in val.lower() and "z" not in val.lower(), f"{sig_name} has X/Z: {val}"
    _record_window("idle_clocked", t0, t1, 0, "post-reset clocked idle, CS_n high, 200 cycles")


@cocotb.test()
async def test_uart_1m_active(dut):
    """Fast 1 Mbaud UART active workload for bounded VCD/OpenSTA power (11 verified bytes)."""
    msg = protocol_cases.MSG
    baud = 1_000_000
    cpb = 50e6 / baud
    p = await start(dut, clock=True)
    await load(p, "uart", BAUD=baud)
    t0 = get_sim_time(unit="ns")
    w = Wire(p, lambda uo, uout, uoe, bus: ({0: 1}, None), {"tx": lambda uo, bus: uo & 1})
    for b in msg:
        await p.push(b)
    n = round((len(msg) * 10 + 20) * cpb)
    await protocol_cases.until(
        p, lambda: len(uart.decode(w.rec["tx"], cpb)) == len(msg) and w.clocks > n // 2, 4 * n
    )
    await ClockCycles(dut.clk, round(2 * cpb))
    w.stop()
    t1 = get_sim_time(unit="ns")
    assert uart.decode(w.rec["tx"], cpb) == [(b, True) for b in msg]
    assert await p.read(0x0010, 1) == [0], "U0: no OVERRUN or LATE"
    _record_window("uart_1m_active", t0, t1, len(msg), "1 Mbaud UART TX 11 B active window")


@cocotb.test()
async def test_uart(dut):
    t0 = get_sim_time(unit="ns")
    await protocol_cases.test_l3_uart_tx.func(dut)
    t1 = get_sim_time(unit="ns")
    # 1M (11B) + 115200 (11B) + 9600 (2B) = 24 bytes verified on uo0
    _record_window("uart_tx_legal", t0, t1, 24, "reused test_l3.test_l3_uart_tx (11+11+2 B)")


@cocotb.test()
async def test_spi(dut):
    t0 = get_sim_time(unit="ns")
    await protocol_cases.test_l3_spi_controller.func(dut)
    t1 = get_sim_time(unit="ns")
    # 3 rates x 6 exchanged bytes = 18 bytes
    _record_window("spi_ctrl_legal", t0, t1, 18, "reused test_l3.test_l3_spi_controller (3x6 B)")


@cocotb.test()
async def test_i2c(dut):
    t0 = get_sim_time(unit="ns")
    await protocol_cases.test_l3_i2c_controller.func(dut)
    t1 = get_sim_time(unit="ns")
    # Per rate: 5 acked writes + 1 acked read-addr + 3 reads = 9 acked/read frames (27 over 3 rates);
    # 1 addr (0xA2) is intentionally NACKed. Payload-only = 18 B.
    _record_window("i2c_ctrl_legal", t0, t1, 27, "reused test_l3.test_l3_i2c_controller (3x9 acked/read byte frames; 18 payload B)")
