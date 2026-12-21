"""Check the wide BITSYNC transmit queue and delimiter hold-back buffer."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, S, TAGS, Wire, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def wide_queue_and_holdback_preserve_word_order(dut):
    period = 128
    program = f"""program bitsync_wide_buffers
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync idle=1 order=msb period={period} sampleofs=0.75 idle_bits=31 nbits=16 rx_nbits=16 delim=flag stuff_n=15 stuff_lvl=1
own uo0 U0
connect U0.tx <- HOST_IN
connect HOST_OUT <- U0.rx
"""
    host = await start(dut, ui=1)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    wire = Wire(host, lambda *_: ({}, {}), {"tx": lambda uo, _bus: uo & 1})
    try:
        word = 0x7555
        await host.push(word)
        await ClockCycles(dut.clk, 20 * period)
        second_word = len(wire.rec["tx"])
        await host.push(0)
        await ClockCycles(dut.clk, 20 * period)
    finally:
        wire.stop()
    samples = wire.rec["tx"][:second_word]
    first = samples.index(0)
    assert [samples[first + index * period + period // 2] for index in range(16)] == [
        (word >> index) & 1 for index in reversed(range(16))
    ]
    assert samples[-1] == 1
    second = wire.rec["tx"][second_word:]
    low = second.index(0)
    assert second == [1] * low + [0] * (16 * period) + [1] * (len(second) - low - 16 * period)

    await host.push((S.PIN_CMD["FRAME"] << 12) | 2048 | 16, TAGS["CTRL"])
    await ClockCycles(dut.clk, 34 * period)
    for bit in [0, 1] * 16:
        await FallingEdge(dut.clk)
        host.set_ui(0, bit)
        await ClockCycles(dut.clk, period)
    assert await host.pop() == (TAGS["EVENT"], 0x555)
    assert await host.pop() is None
    await ClockCycles(dut.clk, 34 * period)
    assert await host.read(HM["unit_flags"]) == [0]
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 4)
