"""Check that U0's RX producer switches from a wire error to a good frame."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, S, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def receive_error_then_valid_frame(dut):
    period = 512
    program = f"""program producer_tag_edges
pin U0: pin_a=ui0 txmode=bitsync rxmode=bitsync idle=1 order=msb period={period} sampleofs=0.75 idle_bits=8 rx_nbits=16 nbits=15 stuff_n=3
connect U0.tx <- HOST_IN accept=CTRL
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])

    async def frame(bits):
        await host.push((S.PIN_CMD["FRAME"] << 12) | 2048 | len(bits), TAGS["CTRL"])
        await ClockCycles(dut.clk, 10 * period)
        for bit in bits:
            host.set_ui(0, bit)
            await ClockCycles(dut.clk, period)
        host.set_ui(0, 1)
        await ClockCycles(dut.clk, period)
        return await host.pop()

    assert await frame([0, 0, 0, 0, 0, 0]) == (TAGS["ERR"], 0x1003)
    assert await frame([0, 1, 0, 1]) == (TAGS["EVENT"], 5)
    assert await host.pop() is None
    assert await host.read(HM["unit_flags"]) == [0]
