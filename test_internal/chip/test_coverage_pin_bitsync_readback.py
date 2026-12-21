"""Exercise BITSYNC readback status and armed response through chip pads."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, S, TAGS, Wire, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def readback_modes_report_distinct_status_and_arm_response(dut):
    period = 512
    program = f"""program bitsync_readback_edges
pin U0: pin_a=uio0 pin_s=ui0 txmode=bitsync rxmode=bitsync idle=1 period={period} sampleofs=0.75 idle_bits=4 nbits=7 oe_auto=true
own uio0 U0
connect U0.tx <- HOST_IN
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1, uio=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])

    async def command(name, arg=0):
        await host.push((S.PIN_CMD[name] << 12) | arg, TAGS["CTRL"])

    for mode, prefix in ((1, 0xC000), (3, 0xF000)):
        await command("SYNC")
        await command("LINE", mode)
        if mode == 3:
            await command("JAM", 0x330)  # arm four high bits after a readback error
        driven = []

        def environment(_uo, out, oe, _bus):
            if oe & 1:
                driven.append(out & 1)
            return {}, {}

        wire = Wire(host, environment, {})
        try:
            await host.push(0)
            await ClockCycles(dut.clk, 10 * period)
            assert await host.pop() == (TAGS["EVENT"], 0x9001)
            status = await host.pop()
            assert status is not None and status[0] == TAGS["EVENT"], status
            assert status[1] & 0xF001 == prefix, status
            assert await host.pop() is None
        finally:
            wire.stop()
        assert 0 in driven
        assert driven.count(1) == (4 * period if mode == 3 else 0), (mode, len(driven))
        assert await host.read(HM["unit_flags"]) == [0]

    # Replace the armed parameters while idle, then disarm them.
    await command("JAM", 0xF10)
    await command("JAM", 0x010)
    await command("JAM", 0x011)
    assert not (int(dut.uio_oe.value) & 1)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 4)
