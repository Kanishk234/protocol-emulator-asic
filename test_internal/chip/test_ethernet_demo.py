"""The 10BASE-T demos through the chip's pads. A line-code demo, not Ethernet support (docs/CLAIMS.md)."""

import random
import zlib

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, TAGS, Wire, load, start
from protomodels import ethernet

CLOCK_NS, CELL_NS = 20, 50
BUFFER = 100
BODY = b"\xff" * 6 + bytes([2, 0, 0, 0, 0, 1]) + b"\x88\xb5" + b"TRIPWIRE 10BASE-T TX" + bytes(26)
DATA, EVENT, ERR = TAGS["DATA"], TAGS["EVENT"], TAGS["ERR"]
GAP = 192                                     # half bits between two frames, at least
TX_LONGEST, RX_LONGEST = 342, 285             # bytes before the CRC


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


async def play(dut, p, rng, levels, ppm, jitter_ns):
    """Put half bits on the line, with random phase and uniform edge jitter."""
    cell, phase = CELL_NS * (1 + ppm / 1e6), rng.random() * CLOCK_NS
    edges, level = [], 0
    for i, value in enumerate(levels):
        if value != level:
            edges.append((phase + i * cell + rng.uniform(-jitter_ns, jitter_ns), value))
            level = value
    level, now = 0, 0
    while now < phase + len(levels) * cell + 600:
        while edges and edges[0][0] <= now:
            level = edges.pop(0)[1]
        await FallingEdge(dut.clk)
        p.set_ui(0, level)
        now += CLOCK_NS


async def receive(dut, p, seed, ppm, jitter_ns):
    """Send one random frame with random phase and uniform edge jitter. Returns (sent, received)."""
    rng = random.Random(seed)
    data = ethernet.frame(rng.randbytes(60))
    await p.push(BUFFER)
    await ClockCycles(dut.clk, 40)
    await play(dut, p, rng, ethernet.cells(data) + [1] * 6 + [0], ppm, jitter_ns)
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
    await p.write(HM["sram"] + BUFFER, [0] * 72)          # a damaged frame can end early, and the rest is read too
    await load(p, "eth10_rx")
    good = 0
    for seed in range(4):
        sent, got = await receive(dut, p, 80 + seed, 100, 8)
        if got is not None and ethernet.fcs_ok(got):
            assert got[:64] == sent
            good += 1
    assert good < 4, "the documented jitter limit has changed"


# ---------------------------------------------------------------- the chip makes and checks the CRC

async def give(p, body):
    """A frame for eth10_tx_crc: its bytes, then the EVENT that sends it. No need to ask whether HOST_IN is free:
    the lane needs about 200 clocks for a byte, and one host write takes more than 300."""
    for byte in body:
        await p.write(HM["host_in"] + DATA, [byte])
    await p.write(HM["host_in"] + EVENT, [0])


async def answer(p, clocks=15000):
    """The next HOST_OUT token. One poll takes more than 500 clocks."""
    for _ in range(clocks // 500):
        token = await p.pop()
        if token:
            return token
    raise AssertionError("the chip gave no answer")


def check_frame(line, at, body):
    """The next frame on the line after clock `at`: every half bit is 2 clocks, and the CRC is what zlib says.
    Returns the clock where it ends."""
    begin = line.index(1, at) - 2             # the first preamble bit is a 1: its low half looks like idle
    data = ethernet.frame(ethernet.pad(body))
    end = begin + 2 * len(ethernet.cells(data))
    assert begin - at >= 2 * GAP or at == 0
    assert line[begin:end] == [level for level in ethernet.cells(data) for _ in range(2)]
    got = ethernet.body(ethernet.bits(line[begin:end:2]))
    assert got[:len(body)] == body and ethernet.fcs_ok(got, max(60, len(body)))
    assert line[end:end + 12] == [1] * 12 and not any(line[end + 12:end + 12 + 2 * GAP])
    return end + 12


async def send(dut, bodies):
    """Send frames through eth10_tx_crc. Returns the line, one level per clock."""
    p = await start(dut)
    await load(p, "eth10_tx_crc")
    wire = Wire(p, lambda *_: ({}, None), {"tx": lambda uo, bus: uo & 1, "txn": lambda uo, bus: uo >> 1 & 1})
    for body in bodies:
        await give(p, body)
        tag, value = await answer(p, 24000)
        assert (tag, value) == ((DATA, max(60, len(body)) + 4) if len(body) <= TX_LONGEST else (ERR, 1))
    await ClockCycles(dut.clk, 1000)
    wire.stop()
    assert all(a != b for a, b in zip(wire.rec["tx"], wire.rec["txn"]))
    return wire.rec["tx"]


@cocotb.test()
async def transmit_with_crc(dut):
    """The host gives 14 and then 61 bytes. The chip fills up the first frame and adds both CRCs."""
    rng = random.Random(1)
    bodies = [rng.randbytes(14), rng.randbytes(61)]
    line = await send(dut, bodies)
    end = check_frame(line, 0, bodies[0])
    end = check_frame(line, end, bodies[1])
    assert not any(line[end:])


@cocotb.test()
async def transmit_longest_with_crc(dut):
    """One byte too many is refused, and nothing goes out. The longest frame does."""
    rng = random.Random(2)
    bodies = [rng.randbytes(TX_LONGEST + 1), rng.randbytes(TX_LONGEST)]
    line = await send(dut, bodies)
    end = check_frame(line, 0, bodies[1])
    assert not any(line[end:])


async def listen(dut):
    """Load eth10_rx_crc, and wait until it has seen a quiet line."""
    p = await start(dut)
    await load(p, "eth10_rx_crc")
    await ClockCycles(dut.clk, 300)
    return p


async def verdict(p, size=60):
    """What the host gets for one frame: its bytes, or None if the chip says that it is damaged."""
    tag, value = await answer(p, 15000 + 330 * size)      # the chip works about 330 clocks on each byte
    if tag == ERR:
        assert value == 1
        return None
    assert tag == EVENT
    got = [await answer(p) for _ in range(value)]
    assert all(tag == DATA for tag, _ in got)
    return bytes(value for _, value in got)


def on_line(data, missing=0):
    """The half bits of a frame without the first `missing` bits of its preamble, and the end-of-frame pulse."""
    return ethernet.cells(data)[2 * missing:] + [1] * 6 + [0] * GAP


@cocotb.parametrize((("jitter_ns", "missing"), [(0, 2), (3, 12), (5, 22)]))
async def receive_with_crc(dut, jitter_ns, missing):
    """The chip finds the start, decodes the bytes and checks the CRC. The second frame lost part of its preamble."""
    p = await listen(dut)
    rng = random.Random(jitter_ns)
    for size, ppm, lost in ((60, -100, 0), (75, 100, missing)):
        body = rng.randbytes(size)
        await play(dut, p, rng, on_line(ethernet.frame(body), lost), ppm, jitter_ns)
        assert await verdict(p, size) == body
    assert await p.pop() is None and await p.read(HM["unit_flags"]) == [0]


@cocotb.test()
async def receive_refuses_damage(dut):
    """One wrong bit in the data, one in the CRC, a short frame with a right CRC, and two bytes too many."""
    p = await listen(dut)
    rng = random.Random(4)
    body = rng.randbytes(60)
    good = ethernet.frame(body)
    data_bit, crc_bit = bytearray(good), bytearray(good)
    data_bit[8 + rng.randrange(60)] ^= 1 << rng.randrange(8)
    crc_bit[68 + rng.randrange(4)] ^= 1 << rng.randrange(8)
    short = good[:8 + 59] + zlib.crc32(body[:59]).to_bytes(4, "little")
    for data in (data_bit, good, crc_bit, short, good + rng.randbytes(2)):
        await play(dut, p, rng, on_line(data), 0, 3)
        assert await verdict(p) == (body if data is good else None)
    assert await p.pop() is None


@cocotb.test()
async def receive_one_at_a_time(dut):
    """A frame that comes while the chip still works on the last one is lost whole. The one after it arrives."""
    p = await listen(dut)
    rng = random.Random(5)
    first, second, third = (rng.randbytes(60) for _ in range(3))
    await play(dut, p, rng, on_line(ethernet.frame(first)) + on_line(ethernet.frame(second)), 0, 3)
    assert await verdict(p) == first
    await play(dut, p, rng, on_line(ethernet.frame(third)), 0, 3)
    assert await verdict(p) == third
    assert await p.pop() is None


@cocotb.test()
async def receive_longest_with_crc(dut):
    """The longest frame fits, also as the first one. One byte more does not, and the chip says so."""
    p = await listen(dut)
    rng = random.Random(6)
    body = rng.randbytes(RX_LONGEST + 1)
    await play(dut, p, rng, on_line(ethernet.frame(body[1:])), -100, 5)
    assert await verdict(p, len(body)) == body[1:]
    await play(dut, p, rng, on_line(ethernet.frame(body)), 100, 5)
    assert await verdict(p, len(body)) is None
    await play(dut, p, rng, on_line(ethernet.frame(body[:60])), 0, 5)
    assert await verdict(p) == body[:60]
    assert await p.pop() is None
