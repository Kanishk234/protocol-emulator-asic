"""Align a scheduled SAMPLE and a linked RX edge on all four pin units."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def linked_sample_wins_on_all_units(dut):
    lines = ["program chip_sample_collision"]
    for unit in range(4):
        lines.extend((
            f"pin U{unit}: pin_a=ui0 pin_b=ui1 rxmode=linked_rx rx_edge=rise rx_nbits=1",
            f"connect U{unit}.tx <- HOST_IN accept=CTRL",
        ))
    lines.append("connect HOST_OUT <- U0.rx tap")
    host = await start(dut, ui=1)
    for address, words in load_sequence(compile_text("\n".join(lines) + "\n")[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    # Replace a 16-bit override with a one-bit override before sampling.
    for width in (16, 1):
        await host.push((S.PIN_CMD["SETN"] << 12) | 32 | width, TAGS["CTRL"])

    seen = set()
    for offset in range(984, 1001):
        await host.write(HM["unit_flags"], [1] * 4)
        await host.push(S.PIN_CMD["SYNC"] << 12, TAGS["CTRL"])
        edge = cocotb.start_soon(drive_edge(dut, host, offset))
        await host.push((S.PIN_CMD["SAMPLE"] << 12) | 1000, TAGS["CTRL"])
        await edge
        await ClockCycles(dut.clk, 32)
        assert await host.pop() == (TAGS["DATA"], 1)
        assert await host.pop() is None
        flags = await host.read(HM["unit_flags"], 4)
        assert all(flag in (0, 1) for flag in flags), flags
        seen.update(unit for unit, flag in enumerate(flags) if flag)
        if seen == set(range(4)):
            break
    assert seen == set(range(4)), seen
    await host.write(HM["unit_flags"], [1] * 4)
    assert await host.read(HM["unit_flags"], 4) == [0] * 4


async def drive_edge(dut, host, offset):
    await ClockCycles(dut.clk, offset, rising=False)
    host.set_ui(1, 1)
    await ClockCycles(dut.clk, 8, rising=False)
    host.set_ui(1, 0)
