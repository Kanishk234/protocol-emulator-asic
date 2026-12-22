"""Exercise BITSYNC SE0 receive and transmit, WAIT and framing diagnostics."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def se0_terminates_receive_and_drives_both_pads(dut):
    period = 128
    program = f"""program bitsync_se0_edges
pin U0: pin_a=uio0 pin_s=uio0 pin_n=uio1 pin_b=uio1 txmode=bitsync rxmode=bitsync idle=1 order=msb period={period} sampleofs=0.75 idle_bits=8 rx_nbits=16 nbits=15 delim=se0 oe_auto=true
own uio0 U0
own uio1 U0
connect U0.tx <- HOST_IN accept=CTRL
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, uio=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])

    async def command(name, arg):
        await host.push((S.PIN_CMD[name] << 12) | arg, TAGS["CTRL"])

    await command("FRAME", 4)
    assert await host.read(HM["unit_flags"]) == [2]
    await host.write(HM["unit_flags"], [2])
    await command("FRAME", 2048 | 16)
    await ClockCycles(dut.clk, 10 * period)
    for levels in (2, 1, 2, 1, 0, 1):
        await FallingEdge(dut.clk)
        dut.uio_in.value = levels
        await ClockCycles(dut.clk, period)
    assert await host.pop() == (TAGS["EVENT"], 5)
    assert await host.pop() is None
    await ClockCycles(dut.clk, 10 * period)

    await command("WAIT", 2)
    await command("JAM", 0x10)
    await command("JAM", 0x11)

    async def capture():
        driven = []
        for _ in range(28 * period):
            await RisingEdge(dut.clk)
            await ReadOnly()
            if int(dut.uio_oe.value) & 3 == 3:
                driven.append(int(dut.uio_out.value) & 3)
        return driven

    monitor = cocotb.start_soon(capture())
    await command("LINE", 0xF10)
    driven = await monitor
    assert driven == [0] * (16 * period) + [1] * period, (len(driven), [driven.count(n) for n in range(4)])
    await FallingEdge(dut.clk)
    assert await host.read(HM["unit_flags"]) == [0]
