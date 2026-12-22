"""Check fractional cursor handoff between whole-chip timed TX words."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, S, TAGS, Wire, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def timed_words_preserve_fractional_cursor(dut):
    period = 512 * 256 + 1
    pads = (0, 1, 2, 4)
    mask = sum(1 << pad for pad in pads)
    lines = ["program timed_fractional_tx"]
    for unit, pad in enumerate(pads):
        lines.extend((
            f"pin U{unit}: pin_a=uo{pad} txmode=shift idle=0 order=lsb nbits=3 period={period}/256",
            f"own uo{pad} U{unit}",
            f"connect U{unit}.tx <- HOST_IN",
        ))
    host = await start(dut)
    for address, words in load_sequence(compile_text("\n".join(lines) + "\n")[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    wire = Wire(host, lambda *_: ({}, {}), {"tx": lambda uo, _bus: uo & mask})
    try:
        await host.push(S.PIN_CMD["SYNC"] << 12, TAGS["CTRL"])
        await host.push((S.PIN_CMD["GAP"] << 12) | 2048, TAGS["CTRL"])
        await host.push(0b101)
        await host.push(0b010)
        await ClockCycles(dut.clk, 8 * 512)
    finally:
        wire.stop()

    samples = wire.rec["tx"]
    edges = [(i, value) for i, value in enumerate(samples[1:], 1) if value != samples[i - 1]]
    assert [value for _, value in edges] == [mask, 0] * 3, edges
    assert [i - edges[0][0] for i, _ in edges] == [n * period // 256 for n in range(6)], edges
    assert await host.read(HM["unit_flags"], 4) == [0] * 4

    # Force a pending width update, SAMPLE and LEVEL in succession after
    # the pending shift start. Check the final scheduled action on the pads.
    for name, argument in (("SYNC", 0), ("GAP", 2048), ("SETN", 0x26),
                           ("SAMPLE", 2048), ("LEVEL", 0xA00)):
        await host.push((S.PIN_CMD[name] << 12) | argument, TAGS["CTRL"])
    await ClockCycles(dut.clk, 5000)
    assert int(dut.uo_out.value) & mask == mask
    assert await host.read(HM["unit_flags"], 4) == [0] * 4
