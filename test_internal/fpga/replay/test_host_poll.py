"""The HOST_OUT polling gap in trw_host, hit through the pins alone.

A UART byte lands at every clock of a status + data read (Pins.poll). On the current RTL one arrival clock
loses the byte with no flag set. HOST_POLL_FIXED=1 expects none.
"""

import os

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, load, start

BIT = 10                                                    # clocks: 5 Mbaud


@cocotb.test()
async def test_byte_at_every_clock_of_a_poll(dut):
    host = await start(dut, ui=1)
    await load(host, "uart", BAUD=50_000_000 // BIT)
    d, lost, count = dut, [], 720

    async def byte(value, delay):
        await ClockCycles(d.clk, delay + 1, rising=False)
        for bit in (0, *(value >> i & 1 for i in range(8)), 1):
            host.set_ui(0, bit)
            await ClockCycles(d.clk, BIT, rising=False)

    for i in range(count):
        sender = cocotb.start_soon(byte(i & 0xFF, i))
        await host.poll()
        await sender
        await ClockCycles(d.clk, 60)
        if not host.outq:
            await host.poll()
        got = [data for _, data in host.outq]
        host.outq.clear()
        if not got:
            lost.append(i)
        else:
            assert got == [i & 0xFF]
    flags = await host.read(HM["unit_flags"], 4)
    d._log.info(f"{len(lost)} of {count} bytes lost, at delays {lost}, unit flags {flags}")
    assert flags == [0] * 4
    assert len(lost) == (0 if os.environ.get("HOST_POLL_FIXED") == "1" else 1)
