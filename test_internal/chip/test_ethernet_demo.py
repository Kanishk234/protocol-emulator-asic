"""The 10BASE-T demos through the chip's pads. A line-code demo, not Ethernet support (docs/CLAIMS.md)."""

import random

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, Wire, load, start
from protomodels import ethernet

CLOCK_NS, CELL_NS = 20, 50
BUFFER = 100
BODY = b"\xff" * 6 + bytes([2, 0, 0, 0, 0, 1]) + b"\x88\xb5" + b"TRIPWIRE 10BASE-T TX" + bytes(26)


@cocotb.test()
async def transmit_one_frame(dut):
    """Every half bit is exactly 2 clocks, so the line is 10BASE-T when the chip runs at 40 MHz."""
    p = await start(dut)
    await load(p, "eth10_tx")
    wire = Wire(p, lambda *_: ({}, None), {"tx": lambda uo, bus: uo & 1, "txn": lambda uo, bus: uo >> 1 & 1})
    await p.push(1)
    await ClockCycles(dut.clk, 2600)
    wire.stop()
    line = wire.rec["tx"]
    assert all(a != b for a, b in zip(line, wire.rec["txn"]))
    data = ethernet.frame(BODY)
    begin = line.index(1) - 2                 # the first preamble bit is a 1: its low half looks like idle
    cells = ethernet.cells(data)
    assert line[begin:begin + 2 * len(cells)] == [level for level in cells for _ in range(2)]
    end = line[begin + 2 * len(cells):]
    assert end[:12] == [1] * 12 and not any(end[12:]), "the end-of-frame pulse is 3 bit times high, then idle"


async def receive(dut, p, seed, ppm, jitter_ns):
    """Send one random frame with random phase and uniform edge jitter. Returns (sent, received)."""
    rng = random.Random(seed)
    data = ethernet.frame(rng.randbytes(60))
    levels = ethernet.cells(data) + [1] * 6 + [0]
    cell, phase = CELL_NS * (1 + ppm / 1e6), rng.random() * CLOCK_NS
    edges, level = [], 0
    for i, value in enumerate(levels):
        if value != level:
            edges.append((phase + i * cell + rng.uniform(-jitter_ns, jitter_ns), value))
            level = value
    await p.push(BUFFER)
    await ClockCycles(dut.clk, 40)
    level, now = 0, 0
    while now < phase + len(levels) * cell + 600:
        while edges and edges[0][0] <= now:
            level = edges.pop(0)[1]
        await FallingEdge(dut.clk)
        p.set_ui(0, level)
        now += CLOCK_NS
    await ClockCycles(dut.clk, 60)
    words = await p.read(HM["sram"] + BUFFER, 72)
    # The engine starts on the first rising edge, half a bit into the preamble.
    cells = [0] + [word >> i & 1 for word in words for i in range(16)]
    return data[8:], ethernet.body(ethernet.bits(cells))


@cocotb.parametrize(jitter_ns=[0, 3, 5])
async def receive_frames(dut, jitter_ns):
    p = await start(dut)
    await load(p, "eth10_rx")
    for seed, ppm in ((1, -100), (2, 0), (3, 100)):
        sent, got = await receive(dut, p, 10 * jitter_ns + seed, ppm, jitter_ns)
        assert got is not None and got[:64] == sent and ethernet.fcs_ok(got)


@cocotb.test()
async def receive_limit(dut):
    """8 ns of jitter is too much at 2.5 clocks per cell. The FCS catches every damaged frame."""
    p = await start(dut)
    await load(p, "eth10_rx")
    good = 0
    for seed in range(4):
        sent, got = await receive(dut, p, 80 + seed, 100, 8)
        if got is not None and ethernet.fcs_ok(got):
            assert got[:64] == sent
            good += 1
    assert good < 4, "the documented jitter limit has changed"
