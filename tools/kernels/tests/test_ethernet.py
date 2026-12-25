"""The 10BASE-T demos on the model. The reference generator knows nothing of the firmware, and zlib gives the CRC."""

import random
import re
import zlib

import pytest

from kernels import PROGRAMS, compile_kernel, load_program
from protomodels import ethernet
from tripsim import Chip
from tripwire_spec import TAGS

BODY = b"\xff" * 6 + bytes([2, 0, 0, 0, 0, 1]) + b"\x88\xb5" + b"TRIPWIRE 10BASE-T TX" + bytes(26)
DATA, EVENT, ERR = TAGS["DATA"], TAGS["EVENT"], TAGS["ERR"]
TX_CLOCK_NS, RX_CLOCK_NS, CELL_NS = 25, 20, 50
GAP_NS = 9600                                 # between two frames
TX_LONGEST, RX_LONGEST = 342, 285             # bytes before the CRC


def holds(sram, words):
    return any(sram[i:i + len(words)] == words for i in range(len(sram)))


def test_transmit_tables():
    table = [ethernet.word(b) for b in range(256)]
    data = ethernet.frame(BODY)
    packed = [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]
    assert holds(compile_kernel("eth10_tx")["sram"], table + packed)


def test_reference_round_trip_and_bad_fcs():
    data = ethernet.frame(BODY)
    received = ethernet.body(ethernet.bits(ethernet.cells(data) + [1] * 6))
    assert received == data[8:] and ethernet.fcs_ok(received)
    damaged = bytes([received[0] ^ 1]) + received[1:]
    assert not ethernet.fcs_ok(damaged)


def test_first_sender_and_receiver():
    """eth10_tx sends its one frame. eth10_rx stores the half bits of a frame, and the host decodes them."""
    chip = Chip(lanes=1)
    load_program(chip, "eth10_tx")
    line = []
    chip.observers.append(lambda c: line.append(c.outputs()[0] & 1))
    chip.host_push(1)
    chip.run_for(3000)
    assert frames(line) == [[v for v in ethernet.cells(ethernet.frame(BODY)) for _ in range(2)] + [1] * 12]

    rng, buffer = random.Random(14), 100
    receiver = Receiver("eth10_rx")
    for jitter_ns in (0, 3, 5):
        data = ethernet.frame(rng.randbytes(60))
        receiver.chip.host_push(buffer)
        receiver.chip.run_for(40)
        receiver.frame(ethernet.cells(data), rng, jitter_ns, 100)
        receiver.chip.run_for(60)
        words = receiver.chip.sram.mem[buffer:buffer + 72]
        cells = [0] + [word >> i & 1 for word in words for i in range(16)]       # it starts half a bit late
        assert ethernet.body(ethernet.bits(cells))[:64] == data[8:]


def test_crc_tables_and_room_for_the_frame():
    table = []
    for value in range(16):
        for _ in range(4):
            value = value >> 1 ^ (0xEDB88320 if value & 1 else 0)
        table.append(value)
    for name, longest in (("eth10_tx_crc", TX_LONGEST + 4), ("eth10_rx_crc", RX_LONGEST + 4)):
        sram = compile_kernel(name)["sram"]
        assert holds(sram, [v & 0xFFFF for v in table] + [v >> 16 for v in table])
        source = (PROGRAMS / f"{name}.trw").read_text()
        buffer = int(re.search(r"^const FRAME = (\d+)", source, re.M)[1])
        assert len(sram) <= buffer, "the code reaches into the buffer"
        assert longest == (511 - buffer if name == "eth10_tx_crc" else 512 - buffer - 8)
    assert holds(compile_kernel("eth10_tx_crc")["sram"], [ethernet.word(b) & 0xFF for b in range(16)])


def send(bodies):
    """Send frames with eth10_tx_crc at a 40 MHz chip clock. Returns (HOST_OUT tokens, line levels per clock)."""
    chip = Chip(lanes=1)
    load_program(chip, "eth10_tx_crc")
    line = []
    chip.observers.append(lambda c: line.append(c.outputs()[0] & 1))
    for body in bodies:
        for byte in body:
            chip.host_push(byte, DATA)
        chip.host_push(0, EVENT)
    for _ in range(400):
        if len(chip.host_out) == len(bodies):
            break
        chip.run_for(1000)
    chip.run_for(1000)
    return list(chip.host_out), line


def frames(line):
    """Split a line into the levels of its frames, each from the start of the first bit to the end of the pulse."""
    out, at = [], 0
    while 1 in line[at:]:
        begin = line.index(1, at) - 2
        at = begin
        while any(line[at:at + 40]):
            at += 1
        out.append(line[begin:at])
    return out


@pytest.mark.parametrize("sizes", [(0, 1, 59, 60, 0), (61, 200), (TX_LONGEST + 1, 64, 400, TX_LONGEST)])
def test_sender_makes_the_crc(sizes):
    rng = random.Random(sum(sizes))
    bodies = [rng.randbytes(n) for n in sizes]
    tokens, line = send(bodies)
    assert tokens == [(DATA, max(60, n) + 4) if n <= TX_LONGEST else (ERR, 1) for n in sizes]
    sent = [ethernet.frame(ethernet.pad(body)) for body in bodies if len(body) <= TX_LONGEST]
    assert frames(line) == [[v for v in ethernet.cells(data) for _ in range(2)] + [1] * 12 for data in sent]


def edges_of(levels, start_ns, cell_ns):
    """The times in ns where the line changes, with the new level."""
    old = [0] + levels[:-1]
    return [(start_ns + i * cell_ns, new) for i, new in enumerate(levels) if new != old[i]]


class Receiver:
    """A receiver on the model at 50 MHz, with a line that changes at any time in ns. The host reads at once."""

    def __init__(self, program="eth10_rx_crc", ui_in=0):
        self.chip, self.tokens = Chip(lanes=1), []
        self.chip.ui_in = ui_in
        load_program(self.chip, program)
        self.chip.observers.append(lambda c: self.tokens.extend(c.host_out) or c.host_out.clear())
        self.chip.run_for(300)

    def play(self, edges, until_ns):
        """`edges` = (time, level) in ns from now."""
        edges, level = sorted(edges), 0
        for clock in range(int(until_ns / RX_CLOCK_NS)):
            while edges and edges[0][0] <= clock * RX_CLOCK_NS:
                level = edges.pop(0)[1]
            self.chip.ui_in = level
            self.chip.step()

    def frame(self, cells, rng, jitter_ns=0.0, ppm=0.0, pulse=6):
        levels, cell = cells + [1] * pulse + [0], CELL_NS * (1 + ppm / 1e6)
        start = GAP_NS + rng.random() * 3000
        edges = [(t + rng.uniform(-jitter_ns, jitter_ns), v) for t, v in edges_of(levels, start, cell)]
        self.play(edges, start + len(levels) * cell)

    def verdict(self, size=60):
        """The bytes of a good frame, None for a damaged one."""
        for _ in range(100 + 2 * size):
            if self.tokens:
                break
            self.chip.run_for(400)
        tag, value = self.tokens.pop(0)
        if tag == ERR:
            assert value == 1
            return None
        assert tag == EVENT
        while len(self.tokens) < value:
            self.chip.run_for(100)
        got, self.tokens = self.tokens[:value], self.tokens[value:]
        assert all(tag == DATA for tag, _ in got)
        return bytes(value for _, value in got)


@pytest.mark.parametrize("jitter_ns", [0, 3, 5])
def test_receiver_checks_the_crc(jitter_ns):
    """Any phase, 100 ppm either way, end pulses of 250 to 450 ns, and up to 62 bits of preamble missing. The start
    delimiter can end at four places in a word."""
    rng = random.Random(jitter_ns)
    receiver = Receiver()
    for size, place in ((60, 0), (61, 2), (64, 4), (90, 6)):
        body = rng.randbytes(size)
        cells = ethernet.cells(ethernet.frame(body))[2 * (place + 8 * rng.randrange(8)):]
        receiver.frame(cells, rng, jitter_ns, rng.uniform(-100, 100), rng.randrange(5, 10))
        assert receiver.verdict(size) == body
    receiver.chip.run_for(3000)
    assert not receiver.tokens and not receiver.chip.pins[0].flags["OVERRUN"]


def error_that_leaves(rest):
    """The error in the four CRC bytes after which the receiver's CRC is wrong by `rest`: 32 steps backwards."""
    for _ in range(32):
        rest = (rest ^ 0xEDB88320) << 1 | 1 if rest >> 31 else rest << 1
    return rest


def test_receiver_refuses_damaged_frames():
    """A wrong bit anywhere after the start delimiter, CRC errors that only one half of the check can see, a short
    frame with a right CRC, zeros only (after the first four of them the CRC looks right), and a good frame with
    more bytes behind it."""
    rng = random.Random(9)
    receiver = Receiver()
    body = rng.randbytes(60)
    good = ethernet.frame(body)
    bad = []
    for k in (64, 64 + 8 * 30 + 5, 64 + 8 * 60, 64 + 8 * 64 - 1):
        data = bytearray(good)
        data[k // 8] ^= 1 << k % 8
        bad.append(data)
    for rest in (0x00000001, 0x00010000):
        bad.append(good[:68] + (int.from_bytes(good[68:], "little") ^ error_that_leaves(rest)).to_bytes(4, "little"))
    bad.append(good[:67] + zlib.crc32(body[:59]).to_bytes(4, "little"))
    bad.append(ethernet.PREAMBLE + bytes(64))
    bad += [good + rng.randbytes(2), good + rng.randbytes(300)]
    for data in bad:
        receiver.frame(ethernet.cells(data)[2 * 2 * rng.randrange(4):], rng)
        assert receiver.verdict(len(data)) is None
        receiver.frame(ethernet.cells(good), rng)
        assert receiver.verdict() == body


def test_receiver_on_a_busy_line():
    """Frames that follow each other without a longer pause. While the chip works on one it misses some, and it must
    not take the rest of a frame that is under way for a new one."""
    rng = random.Random(12)
    receiver = Receiver()
    bodies, edges, at = [rng.randbytes(60) for _ in range(20)], [], GAP_NS
    for body in bodies:
        levels = ethernet.cells(ethernet.frame(body)) + [1] * 6 + [0]
        edges += edges_of(levels, at, CELL_NS)
        at += len(levels) * CELL_NS + GAP_NS
    receiver.play(edges, at)
    got = [receiver.verdict() for _ in range(3)]
    assert got[0] == bodies[0]
    places = [bodies.index(body) for body in got]                  # each one is a whole frame that was sent
    assert places == sorted(places) and len(set(places)) == 3


def test_receiver_longest_frame():
    rng = random.Random(10)
    receiver = Receiver()
    body = rng.randbytes(RX_LONGEST + 1)
    for sent in (body[1:], body, body[1:]):                        # the first frame after the load, too
        receiver.frame(ethernet.cells(ethernet.frame(sent)), rng)
        assert receiver.verdict(len(body)) == (sent if len(sent) == RX_LONGEST else None)


def test_receiver_skips_what_is_not_for_it():
    """Loaded while a frame is on the line, a link pulse, and a frame of 1,500 bytes. The next one arrives each time."""
    rng = random.Random(13)
    body = rng.randbytes(60)
    cells = ethernet.cells(ethernet.frame(body))
    receiver = Receiver(ui_in=1)
    receiver.play(edges_of(cells[333:] + [1] * 6 + [0], 0, CELL_NS), CELL_NS * len(cells))
    receiver.chip.run_for(30000)
    assert not receiver.tokens
    receiver.play([(1000, 1), (1100, 0)], 20000)
    receiver.frame(cells, rng)
    assert receiver.verdict() == body and not receiver.tokens
    receiver.frame(ethernet.cells(ethernet.frame(rng.randbytes(1496))), rng)
    assert receiver.verdict(1496) is None
    receiver.frame(cells, rng)
    assert receiver.verdict() == body and not receiver.tokens


def test_one_chip_to_another():
    """What the sender puts on the line at 40 MHz, the receiver takes at 50 MHz."""
    rng = random.Random(11)
    bodies = [rng.randbytes(42), rng.randbytes(120)]
    _, line = send(bodies)
    receiver = Receiver()
    for body, levels in zip(bodies, frames(line)):
        receiver.play(edges_of(levels + [0], GAP_NS, TX_CLOCK_NS), GAP_NS + TX_CLOCK_NS * (len(levels) + 4))
        assert receiver.verdict(len(body)) == ethernet.pad(body)
