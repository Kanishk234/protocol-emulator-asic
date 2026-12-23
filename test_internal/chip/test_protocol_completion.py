"""Exercise the added firmware on the whole chip through host SPI and pads."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import TAGS, Wire, load, start
from test_serial_peripheral_firmware import PROBES, bits, transactions


@cocotb.test()
async def test_modbus_rtu_rejects_crc_then_releases_good_frame(dut):
    host = await start(dut, ui=1)
    await load(host, "modbus_rtu_rx")
    bit_time = 50_000_000 / 19200
    elapsed = 0.0

    async def hold(level, duration):
        nonlocal elapsed
        host.set_ui(0, level)
        end = elapsed + duration * bit_time
        await ClockCycles(dut.clk, round(end) - round(elapsed), rising=False)
        elapsed = end

    async def send(packet):
        for value in packet:
            frame = [0, *((value >> shift) & 1 for shift in range(8)), value.bit_count() & 1, 1]
            for level in frame:
                await hold(level, 1)
        await hold(1, 44)

    # Read Exception Status request with low-byte-first CRC 41 E2.
    payload = bytes.fromhex("010741e2")
    await hold(1, 44)
    await send(payload[:-1] + b"\xe3")
    assert await host.pop() == (TAGS["ERR"], 3)
    assert await host.pop() is None
    await send(payload)
    assert await host.pop() == (TAGS["EVENT"], len(payload))
    assert [await host.pop() for _ in payload] == [(TAGS["DATA"], value) for value in payload]
    assert await host.pop() is None


@cocotb.test()
async def test_sd_spi_init_cmd55_acmd41_and_cmd58(dut):
    host = await start(dut, ui=1)
    await load(host, "sd_spi_init")
    script = [
        (2, 0x770000000065, bytes([1])),
        (3, 0x694000000077, bytes([1])),
        (2, 0x770000000065, bytes([1])),
        (3, 0x694000000077, bytes([0])),
        (4, 0x7A00000000FD, bytes.fromhex("00c0ff8000")),
    ]
    for selector, packet, reply in script:
        window = (b"\xff" * 8 + reply).ljust(14, b"\xff")
        response = bits((1 << 48) - 1, 48) + bits(int.from_bytes(window, "big"), 112)
        cursor = 0
        previous = 0
        miso = 1

        def peer(uo, out, oe, bus):
            nonlocal previous, cursor, miso
            clock, cs = uo & 1, (uo >> 2) & 1
            if not cs and clock and not previous:
                cursor += 1
            if not cs and previous and not clock and cursor < len(response):
                miso = response[cursor]
            previous = clock
            return {0: miso}, None

        wire = Wire(host, peer, PROBES)
        await host.push(selector, tag=TAGS["EVENT"])
        await ClockCycles(dut.clk, 34_000)
        wire.stop()
        expected = [int.from_bytes(window[index:index + 2], "big") for index in range(0, 14, 2)]
        assert [await host.pop() for _ in expected] == [(TAGS["DATA"], value) for value in expected]
        assert transactions(wire, idle=0) == ([bits(packet, 48) + [1] * 112], [1] * 8)
