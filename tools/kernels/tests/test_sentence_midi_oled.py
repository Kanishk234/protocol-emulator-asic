"""Pin-based checks for sentence validation, MIDI and an OLED transport."""

from functools import reduce
from operator import xor

from kernels import load_program
from protomodels import uart
from tripsim import Chip
from tripsim.isa import TAG_ERR, TAG_EVENT


def test_nmea_receiver_checksum_and_delimiter_recovery():
    chip = Chip(lanes=1)
    load_program(chip, "nmea0183_rx", BAUD=115200)
    chip.settle_inputs(ui=1)
    bodies = (b"GPGLL,4916.45,N,12311.12,W,225444,A", b"GPVTG,089.0,T,,15.2,N,,K")
    checksums = [reduce(xor, body) for body in bodies]
    good = [b"$" + body + (f"*{checksum:02X}\r\n").encode()
            for body, checksum in zip(bodies, checksums)]
    malformed = b"$OLD*??\r\n@" + good[0][:-2] + b"\r!"
    for sample in uart.encode(good[0] + malformed + good[1], 50_000_000 / 115200):
        chip.ui_in = sample
        chip.step()

    assert list(chip.host_out) == [
        (TAG_EVENT, checksums[0]), (TAG_ERR, ord("?")),
        (TAG_ERR, ord("!")), (TAG_EVENT, checksums[1]),
    ]


def test_midi_program_change_channel_and_bytes():
    chip = Chip(lanes=1)
    load_program(chip, "midi_program_change_tx", CHANNEL=9)
    for program in (0, 41, 127):
        chip.host_push(program)
    waveform = bytearray()
    for _ in range(110_000):
        chip.step()
        waveform.append(chip.outputs()[0] & 1)
    assert uart.decode(waveform, 1600) == [
        (value, True) for value in (0xC8, 0, 0xC8, 41, 0xC8, 127)
    ]


def test_ssd1306_dc_polarity_stable_for_each_byte():
    chip = Chip(lanes=1)
    load_program(chip, "ssd1306_spi_write")
    commands = [(0, 0xAE), (0, 0xA4), (1, 0x55), (1, 0xAA), (0, 0xAF)]
    for dc, value in commands:
        chip.host_push((dc << 15) | value)

    captured = []
    bits = []
    previous_clk, previous_cs = 0, 1
    for _ in range(6500):
        chip.step()
        pins = chip.outputs()[0]
        clock, cs, dc = pins & 1, (pins >> 2) & 1, (pins >> 4) & 1
        if not cs and previous_cs:
            frame_dc = dc
        if not cs:
            assert dc == frame_dc
        if clock and not previous_clk:
            assert not cs
            bits.append((pins >> 1) & 1)
        if cs and not previous_cs:
            assert len(bits) == 8 and not clock
            captured.append((frame_dc, int("".join(map(str, bits)), 2)))
            bits.clear()
        previous_clk, previous_cs = clock, cs

    assert captured == commands
    assert not bits
