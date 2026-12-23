"""Run representative serial firmware on the chip through its public pins."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import TAGS, Wire, load, start


def bits(value, width):
    return [(value >> shift) & 1 for shift in range(width - 1, -1, -1)]


def transactions(wire, idle):
    frames, clocks_high, current = [], [], []
    previous_clock, previous_cs = idle, 1
    for clock, data, cs in zip(wire.rec["clock"], wire.rec["data"], wire.rec["cs"]):
        if not cs and previous_cs:
            current = []
        if clock and not previous_clock:
            (clocks_high if cs else current).append(data)
        if cs and not previous_cs:
            assert clock == idle
            frames.append(current)
        previous_clock, previous_cs = clock, cs
    assert previous_cs
    return frames, clocks_high


PROBES = {
    "clock": lambda uo, bus: uo & 1,
    "data": lambda uo, bus: (uo >> 1) & 1,
    "cs": lambda uo, bus: (uo >> 2) & 1,
}


@cocotb.test()
async def test_ht1621_register_prefix_and_lsb_nibble(dut):
    host = await start(dut)
    await load(host, "ht1621_lcd_write")
    wire = Wire(host, lambda *_: ({}, None), PROBES)
    await host.push(0x120B)
    await ClockCycles(dut.clk, 3200)
    wire.stop()
    expected = bits(0b101, 3) + bits(0x12, 6) + [1, 1, 0, 1]
    assert transactions(wire, idle=0) == ([expected], [])


@cocotb.test()
async def test_adxl345_spi_mode3_register_read(dut):
    host = await start(dut)
    await load(host, "adxl345_spi_read")
    response = bits(0xFFE5, 16)
    previous_clock = 1
    cursor, miso = 0, 1

    def peer(uo, out, oe, bus):
        nonlocal previous_clock, cursor, miso
        clock, cs = uo & 1, (uo >> 2) & 1
        if not cs and previous_clock and not clock:
            miso = response[cursor]
            cursor += 1
        previous_clock = clock
        return {0: miso}, None

    wire = Wire(host, peer, PROBES)
    await host.push(0)
    await ClockCycles(dut.clk, 2600)
    assert await host.pop() == (TAGS["DATA"], 0xE5)
    wire.stop()
    assert transactions(wire, idle=1) == ([bits(0x8000, 16)], [])


@cocotb.test()
async def test_sd_cmd0_high_clocks_header_and_r1(dut):
    host = await start(dut, ui=1)
    await load(host, "sd_spi_cmd0")
    response = bits((1 << 48) - 1, 48) + bits(0xFFFF01FFFFFFFFFF, 64)
    previous_clock = 0
    cursor, miso = 0, 1

    def peer(uo, out, oe, bus):
        nonlocal previous_clock, cursor, miso
        clock, cs = uo & 1, (uo >> 2) & 1
        if not cs and clock and not previous_clock:
            cursor += 1
        if not cs and previous_clock and not clock and cursor < len(response):
            miso = response[cursor]
        previous_clock = clock
        return {0: miso}, None

    wire = Wire(host, peer, PROBES)
    await host.push(0, tag=TAGS["EVENT"])
    await ClockCycles(dut.clk, 42_000)
    assert [await host.pop() for _ in range(4)] == [
        (TAGS["DATA"], word) for word in (0xFFFF, 0x01FF, 0xFFFF, 0xFFFF)
    ]
    wire.stop()
    expected = bits(0x400000000095, 48) + [1] * 64
    assert transactions(wire, idle=0) == ([expected], [1] * 80)


@cocotb.test()
async def test_expansion_sd_cmd8_r7_window_and_release_clocks(dut):
    host = await start(dut, ui=1)
    await load(host, "sd_spi_cmd8")
    response = bits(0xFFFFFFFFFFFF, 48) + bits(0xFFFFFF01000001AA, 64)
    previous_clock = 0
    cursor, miso = 0, 1

    def peer(uo, out, oe, bus):
        nonlocal previous_clock, cursor, miso
        clock, cs = uo & 1, (uo >> 2) & 1
        if not cs and clock and not previous_clock:
            cursor += 1
        if not cs and not clock and previous_clock and cursor < len(response):
            miso = response[cursor]
        previous_clock = clock
        return {0: miso}, None

    wire = Wire(host, peer, PROBES)
    await host.push(0, tag=TAGS["EVENT"])
    await ClockCycles(dut.clk, 27_000)
    assert [await host.pop() for _ in range(4)] == [
        (TAGS["DATA"], word) for word in (0xFFFF, 0xFF01, 0, 0x01AA)
    ]
    wire.stop()
    assert transactions(wire, idle=0) == ([bits(0x48000001AA87, 48) + [1] * 64], [1] * 8)


@cocotb.test()
async def test_expansion_ssd1306_three_wire_command_and_data(dut):
    host = await start(dut)
    await load(host, "ssd1306_spi9_write")
    wire = Wire(host, lambda *_: ({}, None), PROBES)
    await host.push(0x00AE)
    await host.push(0x8053)
    await ClockCycles(dut.clk, 2500)
    wire.stop()
    assert transactions(wire, idle=0) == ([bits(0x0AE, 9), bits(0x153, 9)], [])


@cocotb.test()
async def test_backlog_adxl345_burst_with_late_drain(dut):
    host = await start(dut)
    await load(host, "adxl345_spi_xyz")
    reply = [0xEF, 0xFF, 0x23, 0x01, 0x56, 0x04]
    response = [bit for value in [0xA5, *reply] for bit in bits(value, 8)]
    previous_clock = 1
    cursor, miso = 0, 1

    def peer(uo, out, oe, bus):
        nonlocal previous_clock, cursor, miso
        clock, cs = uo & 1, (uo >> 2) & 1
        if not cs and previous_clock and not clock:
            miso = response[cursor]
            cursor += 1
        previous_clock = clock
        return {0: miso}, None

    wire = Wire(host, peer, PROBES)
    await host.push(0, tag=TAGS["EVENT"])
    await ClockCycles(dut.clk, 8000)
    assert [await host.pop() for _ in reply] == [(TAGS["DATA"], value) for value in reply]
    wire.stop()
    assert transactions(wire, idle=1) == ([bits(0xF2, 8) + [0] * 48], [])
