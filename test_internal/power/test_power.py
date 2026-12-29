"""Workloads for the power estimate. Each one records two windows on the same loaded program:

  quiet    the program runs and no data moves
  active   data moves, and every delivered byte is checked

A delivered byte is a payload byte that reached its destination and was compared with what was sent. Commands,
addresses, framing and host polling are not payload.
"""
import json
import os
import random
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge
from cocotb.utils import get_sim_time

ROOT = Path(__file__).resolve().parents[2]
for folder in ("test_internal/chip", "test_internal/sram_bw", "tools", "tools/tripsim"):
    sys.path.insert(0, str(ROOT / folder))
from chiplib import HM, Wire, load, start  # noqa: E402
from protomodels import ethernet, uart  # noqa: E402
from protomodels.spi import SPIController  # noqa: E402
from protomodels.spi_flash import read_request  # noqa: E402

QUIET = 1000                                                  # clocks
windows = {}


async def mark():
    """A time 1 ns before a rising clock edge, in ps."""
    await RisingEdge(cocotb.top.clk)
    return round(get_sim_time("ps")) + 19_000


async def begin(dut):
    dut.dump.value = 1
    await ClockCycles(dut.clk, 2)
    first = await mark()
    await ClockCycles(dut.clk, QUIET)
    windows["quiet"] = [first, await mark()]


async def end(dut, first, delivered, what):
    last = await mark()
    await ClockCycles(dut.clk, 2)
    dut.dump.value = 0
    windows["active"] = [first, last]
    windows["delivered_bytes"] = delivered
    windows["delivered_means"] = what


def save():
    Path(os.environ["POWER_WINDOWS"]).write_text(json.dumps(windows, indent=1) + "\n")


async def boot(dut, **pads):
    dut.dump.value = 0
    return await start(dut, **pads)


@cocotb.test()
async def reset_idle(dut):
    """After reset, nothing loaded, host pins quiet."""
    await boot(dut)
    await begin(dut)
    first = await mark()
    await ClockCycles(dut.clk, 1000)
    await end(dut, first, 0, "none")
    save()


@cocotb.test()
async def uart_send(dut):
    """The earlier 1 Mbaud, 11-byte UART run. Its bytes never touch the SRAM."""
    p = await boot(dut)
    await load(p, "uart", BAUD=1_000_000)
    await begin(dut)
    message = b"TRIPWIRE 42"
    wire = Wire(p, lambda *_: ({}, None), {"tx": lambda uo, bus: uo & 1})
    first = await mark()
    for byte in message:
        await p.push(byte)
    while len(uart.decode(wire.rec["tx"], 50)) < len(message):
        await ClockCycles(dut.clk, 50)
    await end(dut, first, len(message), "UART bytes decoded on uo0")
    wire.stop()
    assert uart.decode(wire.rec["tx"], 50) == [(b, True) for b in message]
    save()


@cocotb.test()
async def spi_memory_read(dut):
    """spi_target_flash answers one READ at 781 kHz. Every SRAM access is a read."""
    p = await boot(dut, ui=4)
    await load(p, "spi_target_flash")
    await begin(dut)
    count, address = 24, 0x40
    controller = SPIController(32, gap=8, tcss=8)
    controller.transfer(read_request(3, address, count))
    wire = Wire(p, lambda uo, out, oe, bus: (dict(zip((1, 0, 2), controller.step(out & 1 if oe & 1 else 1))), None), {})
    first = await mark()
    while not controller.done():
        await ClockCycles(dut.clk, 20)
    await end(dut, first, count, "memory bytes read by the SPI controller")
    wire.stop()
    want = [((73 * i + 19) ^ (i >> 1)) & 255 for i in range(address, address + count)]
    assert controller.results[0][4:] == want
    save()


@cocotb.test()
async def spi_capture(dut):
    """spi_capture stores MOSI bytes in the SRAM at 1.5625 MHz: the most writes for each byte of our programs."""
    p = await boot(dut, ui=4)
    await load(p, "spi_capture")
    await begin(dut)
    sent = random.Random(1).randbytes(48)
    controller = SPIController(16, gap=8, tcss=16)
    controller.transfer(sent)
    wire = Wire(p, lambda uo, out, oe, bus: (dict(zip((1, 0, 2), controller.step(1))), None), {})
    first = await mark()
    while not controller.done():
        await ClockCycles(dut.clk, 20)
    await ClockCycles(dut.clk, 40)
    await end(dut, first, len(sent), "bytes stored in the SRAM, read back later")
    wire.stop()
    assert await p.read(HM["sram"] + 32, 64) == list(sent) + [0xFFFF] * 16
    assert await p.read(HM["unit_flags"], 1) == [0]
    save()


@cocotb.test()
async def uart_ring(dut):
    """uart_rolling_capture receives at 2.08 Mbaud into its SRAM ring."""
    p = await boot(dut, ui=1)
    await load(p, "uart_rolling_capture", PERIOD=24, ARM_ID=123)
    await begin(dut)
    sent = random.Random(2).randbytes(32)
    levels = iter(uart.encode(sent, 24))
    wire = Wire(p, lambda *_: ({0: next(levels, 1)}, None), {})
    first = await mark()
    await ClockCycles(dut.clk, 24 * 10 * len(sent) + 100)
    await end(dut, first, len(sent), "bytes stored in the SRAM, read back later")
    wire.stop()
    assert await p.read(0x80A0, 3) == [len(sent), 0, 123]
    assert await p.read(0x8020, len(sent)) == [0x200 | b << 1 for b in sent]
    save()


@cocotb.test()
async def ethernet_send(dut):
    """eth10_tx sends its stored 72-byte frame. At this bench's 50 MHz the line runs at 12.5 Mb/s, not 10."""
    p = await boot(dut)
    await load(p, "eth10_tx")
    await begin(dut)
    wire = Wire(p, lambda *_: ({}, None), {"tx": lambda uo, bus: uo & 1})
    first = await mark()
    await p.push(1)
    await ClockCycles(dut.clk, 2450)
    await end(dut, first, 72, "frame bytes on the wire, with preamble and FCS")
    wire.stop()
    line = wire.rec["tx"]
    body = b"\xff" * 6 + bytes([2, 0, 0, 0, 0, 1]) + b"\x88\xb5" + b"TRIPWIRE 10BASE-T TX" + bytes(26)
    cells = ethernet.cells(ethernet.frame(body))
    at = line.index(1) - 2
    assert line[at:at + 2 * len(cells)] == [level for level in cells for _ in range(2)]
    save()


@cocotb.test()
async def ethernet_receive(dut):
    """eth10_rx stores a 10 Mb/s frame in the SRAM."""
    from test_ethernet_demo import BUFFER, play
    p = await boot(dut)
    await load(p, "eth10_rx")
    await p.push(BUFFER)
    await begin(dut)
    data = ethernet.frame(random.Random(3).randbytes(60))
    first = await mark()
    await play(dut, p, random.Random(3), ethernet.cells(data) + [1] * 6 + [0], 0, 0)
    await end(dut, first, 64, "frame bytes stored in the SRAM, FCS checked after readback")
    words = await p.read(HM["sram"] + BUFFER, 72)
    got = ethernet.body(ethernet.bits([0] + [w >> i & 1 for w in words for i in range(16)]))
    assert got[:64] == data[8:] and ethernet.fcs_ok(got)
    save()


async def host_burst(dut, write):
    """The host moves 64 words over its SPI port, lanes halted. No instruction fetches: only writes, or only reads."""
    p = await boot(dut)
    words = [random.Random(4).getrandbits(16) for _ in range(1)] + [random.Random(5 + i).getrandbits(16) for i in range(63)]
    if not write:
        await p.write(HM["sram"] + 64, words)
    await begin(dut)
    first = await mark()
    if write:
        await p.write(HM["sram"] + 64, words)
        await end(dut, first, 128, "bytes written to the SRAM, read back later")
    got = await p.read(HM["sram"] + 64, 64)
    if not write:
        await end(dut, first, 128, "bytes read from the SRAM")
    assert got == words
    save()


@cocotb.test()
async def host_write(dut):
    await host_burst(dut, True)


@cocotb.test()
async def host_read(dut):
    await host_burst(dut, False)


@cocotb.test()
async def memory_stress(dut):
    """Both lanes load and store without a pause (the loop of test_internal/sram_bw). A ceiling, not a protocol."""
    from test_sram_bw import _load_routines, _make_ldst_wrap
    p = await boot(dut)
    await _load_routines(p, [_make_ldst_wrap(320, 100), _make_ldst_wrap(384 + 40, 80)])
    await begin(dut)
    await p.write(HM["run"], [3])
    first = await mark()
    await ClockCycles(dut.clk, 1500)
    await end(dut, first, 0, "none")
    await ClockCycles(dut.clk, 3000)
    await p.write(HM["run"], [0])
    assert await p.read(HM["sram"] + 320, 100) == list(range(1, 101))
    assert await p.read(HM["sram"] + 424, 80) == list(range(1, 81))
    save()
