"""Check compiled wire profiles with the independent UART decoder."""

import functools
import operator

from kernels import load_program
from protomodels import uart
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT


def transmit(program, records, wire_bytes, baud=115200):
    chip = Chip(lanes=1)
    load_program(chip, program, BAUD=baud)
    chip.host_push(0, tag=TAG_EVENT)  # idle delimiter produces no empty frame
    for record in records:
        for value in record:
            chip.host_push(value)
        chip.host_push(0, tag=TAG_EVENT)
    clocks_per_bit = 50_000_000 / baud
    line = []
    for _ in range(round((wire_bytes * 10 + 30) * clocks_per_bit)):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    frames = uart.decode(line, clocks_per_bit)
    assert all(valid for _, valid in frames)
    assert not any(chip.pins[0].flags[name] for name in ("LATE", "OVERRUN"))
    return bytes(value for value, _ in frames)


def test_nmea0183_talker():
    bodies = (b"GPVTG,089.0,T,,15.2,N,,K", b"GPGLL,1,N,2,E")
    expected = b"".join(
        b"$" + body + f"*{functools.reduce(operator.xor, body):02X}\r\n".encode()
        for body in bodies
    )
    assert transmit("nmea0183_tx", bodies, len(expected)) == expected


def test_modbus_ascii_transmitter():
    records = (bytes.fromhex("010300000002"), bytes.fromhex("10 06 00 01 FF FF"))
    expected = b"".join(
        b":" + (record + bytes([-sum(record) % 256])).hex().upper().encode() + b"\r\n"
        for record in records
    )
    received = transmit("modbus_ascii_tx", records, len(expected))
    assert all(value.bit_count() % 2 == 0 for value in received)
    assert bytes(value & 0x7F for value in received) == expected


def test_slip_transmitter():
    records = (bytes.fromhex("45 C0 DB 00"), bytes.fromhex("DB C0 7E"))
    expected = bytes.fromhex("C0 45 DB DC DB DD 00 C0 C0 DB DD DB DC 7E C0")
    assert transmit("slip_tx", records, len(expected)) == expected


def test_slip_receiver_recovers_after_invalid_escape():
    chip = Chip(lanes=1)
    load_program(chip, "slip_rx")
    chip.settle_inputs(ui=1)
    stream = bytes.fromhex("C0 C0 45 DB DC DB DD C0 42 DB 01 43 C0 C0 44 C0")
    waveform = uart.encode(stream, 50_000_000 / 115200)
    wave = iter(waveform)
    chip.run_for(len(waveform), env=lambda model: setattr(model, "ui_in", next(wave)))
    chip.run_for(1000, env=lambda model: setattr(model, "ui_in", 1))
    assert list(chip.host_out) == [
        (TAG_DATA, 0x45), (TAG_DATA, 0xC0), (TAG_DATA, 0xDB), (TAG_EVENT, 0),
        (TAG_DATA, 0x42), (TAG_ERR, 1), (TAG_DATA, 0x44), (TAG_EVENT, 0),
    ]
