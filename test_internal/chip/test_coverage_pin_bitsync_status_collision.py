"""Check simultaneous readback and SYNC status ordering in BITSYNC."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def readback_status_precedes_same_cycle_sync_status(dut):
    period = 4096
    program = f"""program bitsync_status_collision
pin U0: pin_a=uio0 pin_s=ui0 txmode=bitsync rxmode=bitsync idle=1 period={period} sampleofs=0 idle_bits=3 nbits=1 oe_auto=true
own uio0 U0
connect U0.tx <- HOST_IN
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1, uio=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    await ClockCycles(dut.clk, 5 * period)
    await host.push((S.PIN_CMD["LINE"] << 12) | 3, TAGS["CTRL"])
    await host.write(HM["host_in"] + TAGS["DATA"], [1])

    # An idle-valued bit can be driven without opening a local frame. Queue
    # SYNC and a dominant bit while that idle-valued bit is still on the pads.
    for _ in range(period + 1):
        await RisingEdge(dut.clk)
        await ReadOnly()
        if int(dut.uio_oe.value) & 1:
            break
    else:
        raise AssertionError("the idle-valued bit was never driven")
    assert int(dut.uio_out.value) & 1
    await FallingEdge(dut.clk)
    await host.write(HM["host_in"] + TAGS["CTRL"], [S.PIN_CMD["SYNC"] << 12])
    await host.write(HM["host_in"] + TAGS["DATA"], [0])
    assert (await host.read(HM["host_status"]))[0] & 0xC000 == 0x4000
    assert int(dut.uio_oe.value) & int(dut.uio_out.value) & 1

    # The external start edge hard-syncs and samples in the same clock.
    # The sample observes the preceding idle output before the join drives.
    await FallingEdge(dut.clk)
    host.set_ui(0, 0)
    await ClockCycles(dut.clk, 12)
    assert await host.pop() == (TAGS["EVENT"], 0xB000)
    assert await host.pop() == (TAGS["EVENT"], 0x9001)
    assert await host.pop() is None
    assert await host.read(HM["unit_flags"]) == [0]
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 4)
