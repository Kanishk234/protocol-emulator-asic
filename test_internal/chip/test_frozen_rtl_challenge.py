"""Wire checks for two new programs on the released chip, loaded over host SPI."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import TAGS, Wire, load, start

DATA, EVENT, ERR = (TAGS[name] for name in ("DATA", "EVENT", "ERR"))


def bits(value, width):
    return [(value >> index) & 1 for index in reversed(range(width))]


def biss_crc(payload):
    """Polynomial long division over position and the two status bits."""
    divisor = 0b1000011
    remainder = payload << 6
    while remainder.bit_length() >= divisor.bit_length():
        remainder ^= divisor << (remainder.bit_length() - divisor.bit_length())
    return remainder ^ 0x3F


async def exchange(p, sequence, idle, sample, period, timeout=0):
    """The peer changes its output on the edge opposite the chip's sample."""
    left = iter(sequence)
    level = next(left)
    previous_clock = idle
    release_after = None
    p.set_ui(0, level)

    def peer(uo, _uio, _oe, _bus):
        nonlocal level, previous_clock, release_after
        if release_after is not None:
            if release_after == 0:
                level = idle
                release_after = None
            else:
                release_after -= 1
        clock = uo & 1
        if clock != previous_clock and clock != sample:
            value = next(left, None)
            if value is None:
                release_after = timeout
            else:
                level = value
        previous_clock = clock
        return {0: level}, None

    wire = Wire(p, peer, {"clock": lambda uo, bus: uo & 1, "data": lambda uo, bus: p.ui & 1})
    await ClockCycles(p.d.clk, 4)
    await p.push(0, EVENT)
    # Read no replies until the burst and any firmware validation have finished.
    await ClockCycles(p.d.clk, len(sequence) * period + 3200)
    wire.stop()
    clock = wire.rec["clock"]
    transitions = [i for i in range(1, len(clock)) if clock[i - 1] != clock[i]]
    edges = [i for i in transitions if clock[i] == sample]
    assert len(edges) == len(sequence)
    assert len(transitions) == 2 * len(sequence)
    assert all(b - a == period // 2 for a, b in zip(transitions, transitions[1:]))
    assert [wire.rec["data"][i] for i in edges] == sequence
    assert clock[-1] == idle
    assert wire.rec["data"][-1] == idle


async def expect_tokens(p, expected):
    assert [await p.pop() for _ in expected] == expected
    assert await p.pop() is None
    assert not any(await p.read(0x0010, 4))


@cocotb.parametrize(period=[40, 20])
async def pdm_microphone_bursts(dut, period):
    p = await start(dut)
    await load(p, "pdm_mic_capture", PERIOD=period)
    for words in ((0x0000, 0xFFFF, 0xA381, 0x5426), (0x8000, 0x00FF, 0x999A, 0x0001)):
        sequence = [bit for word in words for bit in bits(word, 16)]
        await exchange(p, sequence, idle=0, sample=1, period=period)
        await expect_tokens(p, [(DATA, word) for word in words])


@cocotb.parametrize(period=[200, 100])
async def biss_c_position_checks_framing_and_crc(dut, period):
    p = await start(dut, ui=1)
    await load(p, "biss_c_encoder_read", PERIOD=period)
    # The first two falling-edge samples are high, followed by a one-cell
    # ACK, START, and zero CDS. Each rising edge advances the encoder.
    header = [1, 1, 0, 1, 0]
    for position, status, fault in ((0x2B1E5, 3, None), (0x15555, 2, "crc"),
                                     (0x16003, 3, "stop"), (0x3FF01, 1, None)):
        payload = (position << 2) | status
        crc = biss_crc(payload) ^ int(fault == "crc")
        sequence = header + bits(payload, 20) + bits(crc, 6) + [int(fault == "stop")]
        await exchange(p, sequence, idle=1, sample=0, period=period, timeout=1250)
        expected = ([(ERR, 2)] if fault == "crc" else [(ERR, 1)] if fault == "stop"
                    else [(DATA, position & 0xFFFF), (DATA, (status << 2) | (position >> 16))])
        await expect_tokens(p, expected)
