"""L3-PS2 on the model: programs/ps2_host.trw against the reference PS/2 device and sigrok."""

import re
import shutil

import pytest

from kernels import load_program
from protomodels.ps2 import PS2Device
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR
from tripsim.vcd import VcdRecorder
from sigrok_support import decode

DATA, CLK = 0, 1
HALF = 1500                                # 16.7 kHz device clock


def run(dev, chip, clocks, vcd=None):
    rec = None
    if vcd:
        rec = VcdRecorder({"clk": lambda c:(c.uio_in >> CLK) & 1,
                           "data": lambda c:(c.uio_in >> DATA) & 1})
        chip.observers.append(rec)
    for _ in range(clocks):
        _, uio, oe = chip.outputs()
        ours_low = lambda b: ((oe >> b) & 1) and not ((uio >> b) & 1)
        clk = int(dev.clk and not ours_low(CLK))
        data = int(dev.data and not ours_low(DATA))
        chip.uio_in = (0xFF & ~3) | (clk << CLK) | (data << DATA)
        chip.step()
        dev.step(clk, data)
    if rec:
        rec.write(vcd)


def make(send=(), bad_parity=()):
    chip = Chip(lanes=2)
    chip.settle_inputs(uio=0xFF)
    load_program(chip, "ps2_host")
    return chip, PS2Device(HALF, send=send, bad_parity=bad_parity)


def test_device_to_host_with_parity_error(tmp_path):
    chip, dev = make(send=[0x1C, 0xF0, 0x1C, 0x5A, 0x00, 0xFF], bad_parity={3})
    run(dev, chip, 6 * 11 * 2 * HALF + 6 * 5 * HALF + 2000, vcd=tmp_path / "ps2.vcd")
    got = list(chip.host_out)
    assert [d for t, d in got if t == TAG_DATA] == [0x1C, 0xF0, 0x1C, 0x00, 0xFF]
    errs = [d for t, d in got if t == TAG_ERR]
    assert len(errs) == 1 and (errs[0] >> 1) & 0xFF == 0x5A            # the frame with bad parity
    if shutil.which("sigrok-cli"):
        out = decode(tmp_path/'ps2.vcd','ps2:clk=clk:data=data','ps2',required=True)
        data = [int(h, 16) for h in re.findall(r"Data: ([0-9A-Fa-f]{2})\b", out)]
        assert data == [0x1C, 0xF0, 0x1C, 0x5A, 0x00, 0xFF]
        assert out.count("Parity error") == 1


def test_host_to_device():
    chip, dev = make()
    for b in (0xED, 0x02, 0xFF, 0x00):        # "set LEDs", LED mask, reset, a zero byte
        chip.host_push(b)
    run(dev, chip, 4 * (13 * 2 * HALF + 12_000))
    assert dev.received == [(b, True, True) for b in (0xED, 0x02, 0xFF, 0x00)]
    assert all(u.stats["bad_tokens"] == 0 for u in chip.pins)


def test_both_directions_interleaved():
    chip, dev = make(send=[0xFA, 0xAA])      # device: ACK, self-test passed
    chip.host_push(0xFF)                      # host: reset
    run(dev, chip, 3 * (13 * 2 * HALF + 12_000))
    assert dev.received == [(0xFF, True, True)]
    assert [d for t, d in chip.host_out if t == TAG_DATA] == [0xFA, 0xAA]


@pytest.mark.parametrize("half", [1500, 2500])
@pytest.mark.parametrize("part", range(4))
def test_start_inside_a_byte(half, part):
    """The keyboard is sending when the chip starts. The bytes after the next pause are right (BUGS #219)."""
    data = [0xF0, 0x1C, 0x00, 0xFF]
    for start in [4 * half + 22 * half * i // 23 for i in range(24)][part::4]:
        device, chip, got = PS2Device(half, data), None, []
        for clock in range(len(data) * 27 * half + 3000):
            if clock == start:
                chip = Chip(lanes=2)
                chip.settle_inputs(uio=0xFC | device.clk << CLK | device.data << DATA)
                load_program(chip, "ps2_host")
            if chip:
                assert not chip.outputs()[2] & 3
                chip.uio_in = 0xFC | device.clk << CLK | device.data << DATA
                chip.step()
            device.step(device.clk, device.data)
        got = list(chip.host_out)
        want = [(TAG_DATA, byte) for byte in data[1:]]
        assert got[-len(want):] == want and len(got) <= len(want) + 1, (start, got)


@pytest.mark.parametrize("part", range(4))
def test_lost_or_extra_clocks(part):
    """The keyboard stops after any clock of a byte, or the chip counts clocks that were not there. After a pause of 200 us the
    next bytes are right."""
    def frame(byte):
        return [0, *(byte >> i & 1 for i in range(8)), 1 - byte.bit_count() % 2, 1]

    half, still = 1500, [(1, 1, 10_000)]
    for clocks in range(1, 11)[part::4]:
        chip = Chip(lanes=2)
        chip.settle_inputs(uio=0xFF)
        load_program(chip, "ps2_host")
        line = still + [(clock, bit, half) for bit in frame(0xA5)[:clocks] for clock in (1, 0)] + still
        for byte in (0x1C, 0xF0):
            line += [(clock, bit, half) for bit in frame(byte) for clock in (1, 0)] + [(1, 1, 2 * half)]
        for clock, data, length in line:
            chip.uio_in = 0xFC | clock << CLK | data << DATA
            chip.run_for(length)
        assert list(chip.host_out) == [(TAG_DATA, 0x1C), (TAG_DATA, 0xF0)], clocks
