"""Issue #29: 8 Mbaud UART burst capture (1,024/1,024 B) on unmodified v1.1.0 RTL."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "test_internal" / "chip"))

from chiplib import HM, frame_read, load, start  # noqa: E402
from host.host import lane_addr  # noqa: E402
from protomodels import uart  # noqa: E402

IRQ_BIT = 6  # uo_out[6] = IRQ


@cocotb.test()
async def test_uart_8mbaud_1024(dut):
    sim_name = os.environ.get("LOAD_SIM", "unknown")
    out_path = Path(os.environ.get("M8_OUT", str(ROOT / "build" / "issue29" / f"uart8m_{sim_name}.json")))
    n_bytes = 1024
    cpb = 50_000_000 / 8_000_000  # 6.25 clk/bit

    # Include 0x00, 0x00, 0xFF, 0x00 edge bytes to verify 0x00-safe packing
    payload = [(i * 131 + 17) & 0xFF for i in range(n_bytes)]
    payload[0], payload[1], payload[2], payload[3] = 0x00, 0x00, 0xFF, 0x00
    line = uart.encode(payload, cpb, idle_bits=6)

    p = await start(dut, ui=1, uio=0xFF)
    await load(p, "uart_8mbaud_capture", run=False)
    xz_errors = sum(
        1 for sig in ("uo_out", "uio_out", "uio_oe")
        if any(ch in str(getattr(dut, sig).value).lower() for ch in ("x", "z"))
    )
    await p.write(HM["irq_en"], [1 << 8])
    await p.write(HM["run"], [3])
    await ClockCycles(dut.clk, 10)

    # Drive ui0 at exact 6.25 clk/bit concurrently with IRQ-gated direct HOST_OUT drain
    out_direct, parse_direct = frame_read(HM["host_out"], 1)
    got_bytes: list[int] = []
    done_tx = False

    async def driver():
        nonlocal done_tx
        for bit in line:
            p.set_ui(0, bit)
            await ClockCycles(dut.clk, 1)
        p.set_ui(0, 1)
        done_tx = True

    drv_task = cocotb.start_soon(driver())
    idle_wait = 0
    reads = 0
    while len(got_bytes) < n_bytes and idle_wait < 40_000:
        if (int(dut.uo_out.value) >> IRQ_BIT) & 1:
            [w] = parse_direct(await p.xfer(out_direct))
            got_bytes.append(w & 0xFF)
            got_bytes.append((w >> 8) & 0xFF)
            reads += 1
            idle_wait = 0
        else:
            await ClockCycles(dut.clk, 1)
            if done_tx:
                idle_wait += 1
    await drv_task

    [u0_flags] = await p.read(HM["unit_flags"], 1)
    [l0_err] = await p.read(lane_addr(0, "r3"), 1)
    [l1_flags] = await p.read(lane_addr(1, "flags"), 1)
    l1_ovr = (l1_flags >> 2) & 1
    exact = got_bytes == payload

    res = {
        "schema": "tripwire.issue29.uart8m.v1",
        "sim": sim_name,
        "baud": 8_000_000,
        "cpb": cpb,
        "offered_bytes": n_bytes,
        "received_bytes": len(got_bytes),
        "exact_match": exact,
        "host_reads": reads,
        "u0_flags": u0_flags,
        "l0_framing_errors": l0_err,
        "l1_ring_overflow": l1_ovr,
        "xz_errors_post_reset": xz_errors,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    dut._log.info(f"[8Mbaud] {res}")
    assert xz_errors == 0
    assert exact, f"Mismatch: got {len(got_bytes)}/{n_bytes}"
    assert u0_flags == 0 and l0_err == 0 and l1_ovr == 0
