"""Check whole-chip PULSE timing with the maximum prescaler."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, Wire, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def pulse_prescaler_counts_all_eight_bits(dut):
    program = """program pulse_prescale_edges
pin U0: pin_a=uo0 txmode=pulse idle=0 order=msb nbits=2 presc=256 sym0_first=1 sym0_t1=2 sym0_t2=3 sym1_first=1 sym1_t1=3 sym1_t2=1
own uo0 U0
connect U0.tx <- HOST_IN
"""
    host = await start(dut)
    for address, words in load_sequence(compile_text(program)[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    wire = Wire(host, lambda *_: ({}, {}), {"tx": lambda uo, _bus: uo & 1})
    try:
        await host.push(1)
        await ClockCycles(dut.clk, 10 * 256)
    finally:
        wire.stop()
    samples = wire.rec["tx"]
    start_edge = samples.index(1)
    assert samples[start_edge:] == (
        [1] * 512 + [0] * 768 + [1] * 768 + [0] * (len(samples) - start_edge - 2048)
    )
    assert await host.read(HM["unit_flags"]) == [0]
