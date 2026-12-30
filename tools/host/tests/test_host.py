"""tools/host: §9 frames, and the load sequence of every shipped program checked against the D-046 map with
a software register model (the RTL side is checked by test_internal/host and, later, the pin-level tests)."""

import pathlib

import pytest

import tripc
import tripwire_spec as S
from host import HM, Host, RegisterModel, frame_read, frame_write, load_sequence, port_word, slot_words
from host.host import LANES, PC_WORDS, UNITS, clear_sequence, lane_addr

PROGRAMS = sorted((pathlib.Path(__file__).resolve().parents[3] / "programs").glob("*.trw"))
ACCESS = {"run", "step", "irq_en", "unit_flags", "slots", "ports", "dropped", "pin_cfg", "owners", "lanes",
          "host_in", "sram"}


def block_of(addr):
    for name, (base, n) in S.HOST_MAP.items():
        if base <= addr < base + n:
            return name
    return None


def test_frames():
    assert frame_write(0x2001, [0xBEEF, 0x0102]) == bytes([0x80, 0x20, 0x01, 0xBE, 0xEF, 0x01, 0x02])
    out, parse = frame_read(0x5004, 2)
    assert out == bytes([0x00, 0x50, 0x04, 0, 0, 0, 0, 0])
    assert parse(bytes([0xFF] * 4 + [0x12, 0x34, 0xAB, 0xCD])) == [0x1234, 0xABCD]


def test_encodings():
    w = (1 << 53) - 1
    assert slot_words(w) == [0xFFFF, 0xFFFF, 0xFFFF, 0x1F]
    sel = UNITS + 1                                     # L0.I1: U*.rx, HOST_IN, then L1.O0
    assert port_word("L0.I1", "L1.O0", "tap", 0b0101) == 1 | 1 << 1 | sel << 2 | 0b0101 << 6
    assert PC_WORDS == 22
    assert (UNITS, LANES) == (len(S.PIN_UNIT_FEATURES), sum(c.endswith(".I0") for c in S.FABRIC_CONSUMERS))


@pytest.mark.parametrize("path", PROGRAMS, ids=lambda p: p.stem)
def test_load_sequence_programs_every_register(path):
    """§14 H1: halt first; every unit block, all owners, all 13 ports, all 12 slots + K and r0-r3/STATE of
    each used lane, the SRAM; RUN last. Every address is a writable register of the map."""
    image, _ = tripc.compile_file(path)
    seq = load_sequence(image)
    assert seq[0] == (HM["run"], [0])
    used = sorted(int(n[1:]) for n in image["lanes"])
    assert used
    assert seq[-1] == (HM["run"], [sum(1 << k for k in used)])
    m = RegisterModel()
    for addr, words in seq:
        for i in range(len(words)):
            assert block_of(addr + i) in ACCESS, hex(addr + i)
        m.write(addr, words)
    for k in used:
        lane = image["lanes"][f"L{k}"]
        want = [int(w, 16) for w in lane["slots"]] + [0] * (12 - len(lane["slots"]))
        assert [m.slot(k, s) for s in range(12)] == want
        assert [m.mem[HM["slots"] | k << 8 | 12 << 4 | i] for i in range(4)] == lane["k"]
        assert [m.mem[lane_addr(k, f"r{i}")] for i in range(4)] == lane["regs"]
        assert m.mem[lane_addr(k, "state")] == 0
    for u in range(UNITS):
        regs = [int(w, 16) for w in image["pin_regs"][f"U{u}"]][:PC_WORDS]
        assert [m.mem[HM["pin_cfg"] + 32 * u + i] for i in range(PC_WORDS)] == regs
    owners = {pad: m.mem.get(HM["owners"] + pad - 8) for pad in range(8, 24)}
    for pad, unit in image["own"]:
        assert owners[pad] == unit
    assert all(v in (None, 7) or (p, v) in map(tuple, image["own"]) for p, v in owners.items())
    conn = {c[0]: c for c in image["connect"]}
    for c, port in enumerate(S.FABRIC_CONSUMERS):
        v = m.mem[HM["ports"] + c]
        if port in conn:
            _, prod, mode, acc = conn[port]
            assert v & 1 and (v >> 2 & 15) == S.LEGAL_SOURCES[port].index(prod)
            assert (v >> 1 & 1) == (mode == "tap") and (v >> 6 & 15) == acc
        else:
            assert v == 0
    if image["routines"]:
        assert [m.mem[HM["sram"] + i] for i in range(len(image["sram"]))] == image["sram"]


class FakeChip:
    """Just enough of the chip's SPI side for the client: a byte-level decoder over a RegisterModel,
    with HOST_IN / HOST_OUT."""

    def __init__(self):
        self.m = RegisterModel()
        self.hin = None
        self.hout = [(2, 0x55AA)]

    def xfer(self, data):
        cmd, addr = data[0], data[1] << 8 | data[2]
        if cmd & 0x80:
            words = [data[i] << 8 | data[i + 1] for i in range(3, len(data), 2)]
            for i, w in enumerate(words):
                a = addr + i
                if HM["host_in"] <= a < HM["host_in"] + 4 and self.hin is None:
                    self.hin = (a & 3, w)
            self.m.write(addr, words)
            return bytes(len(data))
        n = (len(data) - 4) // 2
        out = []
        sampled_avail = None
        for i in range(n):
            a = addr + i
            if a == HM["host_status"]:
                sampled_avail = bool(self.hout)
                v = (bool(self.hout)) << 15 | (self.hin is None) << 14 | (self.hout[0][0] if self.hout else 0)
            elif a == HM["host_out"]:
                v = self.hout.pop(0)[1] if self.hout and sampled_avail is not False else 0
            else:
                v = self.m.mem.get(a, 0)
            out += [v >> 8, v & 0xFF]
        return bytes(4) + bytes(out)


def test_client_push_pop_and_load():
    chip = FakeChip()
    h = Host(chip.xfer)
    assert h.push(0x1234, tag=1) and chip.hin == (1, 0x1234)
    assert not h.push(0x9999), "HOST_IN busy: the push must be refused"
    assert h.pop() == (2, 0x55AA) and h.pop() is None
    image, _ = tripc.compile_file(PROGRAMS[0])
    h.load(image)
    assert chip.m.run == sum(1 << int(n[1:]) for n in image["lanes"])


def test_load_refuses_a_chip_that_has_run():
    """BUGS #157: v1.1.0 stays live after a clear. Only a reset helps there, so the load must not go ahead."""
    writes = []

    def xfer(frame):
        if frame[0] & 0x80:
            writes.append(frame)
            return bytes(len(frame))
        assert frame[1:3] == HM["run"].to_bytes(2, "big")
        return bytes([0, 0, 0, 0, 0x80, 0])                    # halted, but live since the last RUN

    image, _ = tripc.compile_file(PROGRAMS[0])
    with pytest.raises(RuntimeError, match="rst_n"):
        Host(xfer).load(image)
    assert writes == [frame_write(address, words) for address, words in clear_sequence()]


@pytest.mark.parametrize("has_run", [True, False])
def test_load_always_clears_the_chip(has_run):
    """BUGS #206: also a chip that is not live can hold the settings of a load without a RUN, or of one that was broken off."""
    image, _ = tripc.compile_file(PROGRAMS[0])
    writes, live = [], [has_run]

    def xfer(frame):
        if frame[0] & 0x80:
            writes.append(frame)
            live[0] &= frame[1:3] != HM["run"].to_bytes(2, "big") or not frame[3] >> 7
            return bytes(len(frame))
        return bytes([0, 0, 0, 0, live[0] << 7, 0])

    Host(xfer).load(image)
    assert writes == [frame_write(address, words) for address, words in clear_sequence() + load_sequence(image)]


def test_a_program_without_lanes_runs_an_empty_lane():
    """BUGS #208: the pin units work only after a RUN."""
    image, _ = tripc.compile_text("program wires\npin U0: pin_a=uo0 txmode=shift nbits=8\nown uo0 U0\nconnect U0.tx <- HOST_IN\n")
    seq = load_sequence(image)
    assert seq[-1] == (HM["run"], [1])
    m = RegisterModel()
    for addr, words in seq:
        m.write(addr, words)
    assert [m.slot(0, s) for s in range(12)] == [0] * 12


def test_pop_reads_status_and_token_in_one_frame():
    seen = []
    replies = iter([bytes.fromhex("00000000800355aa"), bytes.fromhex("000000000003aaaa")])

    def exchange(frame):
        seen.append(frame)
        return next(replies)

    h = Host(exchange)
    assert h.pop_burst() == (3, 0x55aa)
    assert h.pop_burst() is None
    assert seen == [bytes.fromhex("0060040000000000")] * 2


def test_push_wait_never_retries_unknown_write():
    frames = []

    def xfer(frame):
        frames.append(frame)
        if frame[0] & 0x80:
            raise OSError("ambiguous transport completion")
        return bytes([0, 0, 0, 0, 0x40, 0])

    host = Host(xfer)
    for n in (0, -1, True, 1.5):
        with pytest.raises(ValueError, match="max_polls"):
            host.push_wait(12, max_polls=n)
    assert not frames
    with pytest.raises(OSError, match="ambiguous"):
        host.push_wait(12, max_polls=5)
    assert len(frames) == 2
