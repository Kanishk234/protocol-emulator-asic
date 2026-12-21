"""Check both levels of a BITSYNC response and its programmed length."""

import cocotb
from cocotb.triggers import ClockCycles, ReadOnly, RisingEdge

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def bitsync_responses_have_programmed_level_and_length(dut):
    period = 128
    program = f"""program bitsync_response_edges
pin U0: pin_a=uio0 txmode=bitsync rxmode=bitsync idle=1 period={period} sampleofs=0.75 idle_bits=8 oe_auto=true
own uio0 U0
connect U0.tx <- HOST_IN accept=CTRL
"""
    host = await start(dut, uio=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])

    async def capture(clocks):
        driven = []
        for _ in range(clocks):
            await RisingEdge(dut.clk)
            await ReadOnly()
            if int(dut.uio_oe.value) & 1:
                driven.append(int(dut.uio_out.value) & 1)
        return driven

    for level, bits, delay in ((1, 3, 2), (0, 16, 4)):
        monitor = cocotb.start_soon(capture(30 * period))
        argument = ((bits - 1) << 8) | ((delay - 1) << 6) | (level << 5)
        await host.push((S.PIN_CMD["JAM"] << 12) | argument, TAGS["CTRL"])
        driven = await monitor
        assert driven == [level] * (bits * period), (level, bits, len(driven))
        await ClockCycles(dut.clk, 2)
    assert await host.read(HM["unit_flags"]) == [0]
