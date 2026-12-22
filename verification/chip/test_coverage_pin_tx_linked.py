"""Check preload, a continuous linked word join and select abort."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, TAGS, Wire, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def linked_words_join_and_abort_on_each_unit(dut):
    pads = (0, 1, 2, 4)
    mask = sum(1 << pad for pad in pads)
    lines = ["program linked_tx_join"]
    for unit, pad in enumerate(pads):
        lines.extend((
            f"pin U{unit}: pin_a=uo{pad} pin_b=ui1 pin_c=ui2 c_active=true txmode=shift tx_edge=rise tx_preload=true nbits=2 idle=0 order=lsb",
            f"own uo{pad} U{unit}",
            f"connect U{unit}.tx <- HOST_IN accept=DATA",
        ))
    host = await start(dut, ui=4)
    for address, words in load_sequence(compile_text("\n".join(lines) + "\n")[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    wire = Wire(host, lambda *_: ({}, {}), {"tx": lambda uo, _bus: uo & mask})

    async def settle():
        await ClockCycles(dut.clk, 12)
        return wire.rec["tx"][-1]

    async def edge():
        await FallingEdge(dut.clk)
        host.set_ui(1, 1)
        value = await settle()
        await FallingEdge(dut.clk)
        host.set_ui(1, 0)
        assert await settle() == value
        return value

    try:
        await host.push(1)
        assert await settle() == mask      # preload the first bit without a clock edge
        await host.push(3)                 # wait behind the first word
        assert await edge() == 0          # finish the first word
        assert await edge() == mask       # join the next word without an idle bit
        await FallingEdge(dut.clk)
        host.set_ui(2, 0)
        assert await settle() == 0        # deselection aborts the last bit
        assert await edge() == 0

        # Move the next HOST_IN publication across the join edge. Early and
        # same-clock publication both keep the line high across the boundary.
        seamless = 0
        for offset in range(318, 326):
            await FallingEdge(dut.clk)
            host.set_ui(2, 1)
            await settle()
            await host.push(3)
            assert await edge() == mask

            async def join_edge():
                await ClockCycles(dut.clk, offset, rising=False)
                host.set_ui(1, 1)
                await ClockCycles(dut.clk, 10, rising=False)
                host.set_ui(1, 0)

            index = len(wire.rec["tx"])
            rendezvous = cocotb.start_soon(join_edge())
            await host.write(HM["host_in"] + TAGS["DATA"], [1])
            await rendezvous
            assert await settle() == mask
            seamless += all(value == mask for value in wire.rec["tx"][index:])
            assert await edge() == 0
            await FallingEdge(dut.clk)
            host.set_ui(2, 0)
            assert await settle() == 0
        assert seamless
    finally:
        wire.stop()
    assert await host.read(HM["unit_flags"], 4) == [0] * 4
