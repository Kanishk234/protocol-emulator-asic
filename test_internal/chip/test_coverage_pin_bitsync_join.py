"""Exercise a queued BITSYNC transmission joining an external start edge."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def pending_sync_joins_a_dominant_edge(dut):
    period = 2048
    program = f"""program bitsync_external_join
pin U0: pin_a=uio0 pin_s=ui0 txmode=bitsync rxmode=bitsync idle=1 period={period} sampleofs=0.75 idle_bits=3 nbits=3 oe_auto=true
own uio0 U0
connect U0.tx <- HOST_IN
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1, uio=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    await ClockCycles(dut.clk, 4 * period)
    await host.push(S.PIN_CMD["SYNC"] << 12, TAGS["CTRL"])
    await host.write(HM["host_in"] + TAGS["DATA"], [0])
    assert not (int(dut.uio_oe.value) & 1)
    await FallingEdge(dut.clk)
    host.set_ui(0, 0)
    for _ in range(8):
        await RisingEdge(dut.clk)
        await ReadOnly()
        if int(dut.uio_oe.value) & 1:
            break
    else:
        raise AssertionError("U0 missed the peer's dominant edge")
    assert not (int(dut.uio_out.value) & 1)
    await FallingEdge(dut.clk)
    assert await host.pop() == (TAGS["EVENT"], 0x9001)
    await ClockCycles(dut.clk, 4 * period)
    assert not (int(dut.uio_oe.value) & 1)
    assert await host.read(HM["unit_flags"]) == [0]
