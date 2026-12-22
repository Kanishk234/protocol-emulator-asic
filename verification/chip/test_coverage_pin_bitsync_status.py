"""Check BITSYNC status payload retention while HOST_OUT is blocked."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def blocked_readback_keeps_the_first_two_status_words(dut):
    period = 64
    program = f"""program bitsync_readback_queue
pin U0: pin_a=uio0 pin_s=ui0 txmode=bitsync rxmode=bitsync idle=1 period={period} sampleofs=0.75 idle_bits=3 nbits=16 oe_auto=true
own uio0 U0
connect U0.tx <- HOST_IN
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1, uio=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    await host.push((S.PIN_CMD["LINE"] << 12) | 2, TAGS["CTRL"])

    await host.push((S.PIN_CMD["FRAME"] << 12) | 2049, TAGS["CTRL"])
    await ClockCycles(dut.clk, 5 * period)
    await FallingEdge(dut.clk)
    host.set_ui(0, 0)
    await ClockCycles(dut.clk, 3 * period)
    assert await host.pop() == (TAGS["EVENT"], 0)

    first_counts = set()
    for offset in range(20):
        assert (await host.read(HM["host_status"]))[0] & 0x4000
        await host.write(HM["host_in"] + TAGS["DATA"], [0xFFFF])
        # Leave the blocking subscriber alone until all sixteen samples have
        # reported, then read the producer word and the pending status word.
        await ClockCycles(dut.clk, 18 * period + offset * 17)
        first, second = await host.pop(), await host.pop()
        assert first is not None and second is not None
        assert first[0] == second[0] == TAGS["EVENT"]
        assert first[1] & 0xF001 == second[1] & 0xF001 == 0xA000
        a, b = (first[1] >> 1) & 0x7FF, (second[1] >> 1) & 0x7FF
        assert b == (a + 1) & 0x7FF, (first, second)
        first_counts.add(a)
        assert await host.pop() is None
        assert await host.read(HM["unit_flags"]) == [1]
        await host.write(HM["unit_flags"], [1])
    assert len(first_counts) >= 15, first_counts
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 4)
