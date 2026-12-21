"""Check an aborted BITSYNC frame and a later clean delimited frame."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def flag_receiver_reports_abort_and_recovers(dut):
    period = 128
    program = f"""program bitsync_abort_edges
pin U0: pin_a=ui0 txmode=bitsync rxmode=bitsync idle=1 order=msb period={period} sampleofs=0.75 idle_bits=31 rx_nbits=16 delim=flag stuff_n=5 stuff_lvl=1
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])

    async def send(bits):
        await ClockCycles(dut.clk, 34 * period)
        for bit in bits:
            await FallingEdge(dut.clk)
            host.set_ui(0, bit)
            await ClockCycles(dut.clk, period)
        await FallingEdge(dut.clk)
        host.set_ui(0, 1)
        await ClockCycles(dut.clk, period)

    payload = [0, 1] * 5
    await send(payload + [1] * 6)
    assert await host.pop() == (TAGS["ERR"], 0x200F)
    assert await host.pop() is None

    flag = [0, 1, 1, 1, 1, 1, 1, 0]
    await send(flag + payload + flag)
    assert await host.pop() == (TAGS["EVENT"], 0x155)
    assert await host.pop() is None
    assert await host.read(HM["unit_flags"]) == [0]
