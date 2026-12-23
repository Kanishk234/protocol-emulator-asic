"""Check selected extension firmware through the host SPI and protocol pins."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import TAGS, Wire, load, start


@cocotb.test()
async def test_mcp23s17_register_write(dut):
    host = await start(dut)
    await load(host, "mcp23s17_write", ADDRESS=5)
    wire = Wire(host, lambda *_: ({}, None), {
        "clock": lambda uo, bus: uo & 1,
        "data": lambda uo, bus: (uo >> 1) & 1,
        "cs": lambda uo, bus: (uo >> 2) & 1,
    })
    writes = [(0x00, 0xF0), (0x12, 0xA5)]
    for register, value in writes:
        await host.push((register << 8) | value)
    await ClockCycles(dut.clk, 6000)
    wire.stop()

    actual, bits = [], []
    previous_clock, previous_cs = 0, 1
    for clock, data, cs in zip(wire.rec["clock"], wire.rec["data"], wire.rec["cs"]):
        if clock and not previous_clock:
            assert not cs
            bits.append(data)
        if cs and not previous_cs:
            assert not clock and len(bits) == 24
            actual.append(int("".join(map(str, bits)), 2).to_bytes(3, "big"))
            bits.clear()
        previous_clock, previous_cs = clock, cs
    assert actual == [bytes((0x4A, reg, value)) for reg, value in writes]
    assert not bits


@cocotb.test()
async def test_mdio_clause22_write(dut):
    host = await start(dut, uio=1)
    await load(host, "mdio_clause22_write")
    drive_faults = []

    def peer(uo, pad_out, pad_oe, bus):
        if pad_out & pad_oe & 1:
            drive_faults.append(uo)
        return {}, None

    wire = Wire(host, peer, {
        "mdc": lambda uo, bus: uo & 1,
        "mdio": lambda uo, bus: bus & 1,
    })
    phy, register, value = 14, 30, 0x0AAA
    await host.push((phy << 5) | register, tag=TAGS["EVENT"])
    await host.push(value)
    await ClockCycles(dut.clk, 7300)
    wire.stop()

    actual = [data for previous, current, data in zip(
        [0] + wire.rec["mdc"], wire.rec["mdc"], wire.rec["mdio"]
    ) if current and not previous]
    body = (0b0101 << 28) | (phy << 23) | (register << 18) | (0b10 << 16) | value
    assert actual == [1] * 32 + [(body >> bit) & 1 for bit in range(31, -1, -1)]
    assert not drive_faults


@cocotb.test()
async def test_sk6812_full_pixel_after_two_host_writes(dut):
    host = await start(dut)
    await load(host, "sk6812_rgbw_pixel")
    wire = Wire(host, lambda *_: ({}, None), {"data": lambda uo, bus: uo & 1})

    await host.push(0x9AC3)
    await ClockCycles(dut.clk, 800)
    assert not any(wire.rec["data"])
    await host.push(0x7F10)
    await ClockCycles(dut.clk, 7200)
    wire.stop()

    data = wire.rec["data"]
    rising = [i for i in range(1, len(data)) if data[i] and not data[i - 1]]
    falling = [i for i in range(1, len(data)) if data[i - 1] and not data[i]]
    assert [b - a for a, b in zip(rising, falling)] == [
        30 if 0x9AC37F10 >> bit & 1 else 15 for bit in range(31, -1, -1)
    ]
    intervals = [b - a for a, b in zip(rising, rising[1:])]
    assert intervals[:15] + intervals[16:] == [60] * 30
    # The boundary between the two 16-bit transfers may add a short
    # low interval. Keep it within 80 ns of the intra-word period.
    assert 60 <= intervals[15] <= 64, intervals
