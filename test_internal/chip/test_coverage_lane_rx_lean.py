"""Replace an EVENT with DATA in the registered lean RX producers."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, TAGS, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def lean_producer_event_then_data(dut):
    for unit in (1, 3):
        program = f"""program lean_producer_tags
pin U{unit}: pin_a=ui0 pin_b=ui1 pin_c=ui2 rxmode=linked_rx rx_edge=rise rx_nbits=1 c_active=true ev_pin=c ev_edge=rise
connect L0.I0 <- U{unit}.rx
connect HOST_OUT <- L0.O0
lane L0:
    states IDLE
    slot: when IDLE, I0 is EVENT do MOV O0 <- I0, tag EVENT, deq
    slot: when IDLE, I0 is DATA do MOV O0 <- I0, tag DATA, deq
"""
        host = await start(dut, ui=1, clock=(unit == 1))
        for address, words in load_sequence(compile_text(program)[0]):
            await host.write(address, words)
        await FallingEdge(dut.clk)
        host.set_ui(2, 1)
        await ClockCycles(dut.clk, 8)
        event = await host.pop()
        assert event is not None and event[0] == TAGS["EVENT"] and event[1] >> 15 == 1
        await FallingEdge(dut.clk)
        host.set_ui(1, 1)
        await ClockCycles(dut.clk, 8)
        assert await host.pop() == (TAGS["DATA"], 1)
        assert await host.pop() is None
        assert await host.read(HM["unit_flags"] + unit) == [0]
