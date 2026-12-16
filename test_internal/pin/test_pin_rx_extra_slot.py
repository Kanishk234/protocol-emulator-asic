"""Real pin RX + native producer, with independently scripted blocking port."""
import os

import cocotb

from pinlib import DATA, PAD, PinTb, encode, enum, q8
from test_pin_rx import frame, uart_bits

UI0 = PAD["ui0"]
RATE = 50
START = 200
# Two synchroniser clocks; SHIFT_RX completion at start + 2 + 9.5 bits.
OFFER = START + 2 + int(9.5 * RATE)
VALUES = (0xA5, 0x00, 0xFF, 0x5A)


async def exercise(dut, release_first_early):
    tb = PinTb(dut)
    await tb.start(encode(rxmode=enum("rxmode", "shift_rx"), idle=1, pin_a=UI0,
                          period=q8(RATE), sampleofs=q8(RATE) // 2, rx_nbits=10,
                          autorearm=1), sub_ready=False)
    tb.drive_bits(START, UI0, [bit for val in VALUES for bit in uart_bits(val)], RATE)
    release = OFFER + 2 * 10 * RATE
    if release_first_early:
        tb.poke(OFFER + 1, sub_ready=1)
    tb.poke(release, sub_ready=1)
    # Keep the consumer live from the next clock onward.
    tb.pokes[release + 1]["sub_ready"] = 1
    delivered = []

    async def monitor():
        for clock in range(OFFER + 3 * 10 * RATE + 24):
            await tb.until(clock)
            if int(dut.sub_take.value):
                delivered.append(int(dut.p_tok.value))
    watcher = cocotb.start_soon(monitor())
    await watcher
    return tb, delivered


@cocotb.test()
async def test_1mbaud_same_edge_uart_rx(dut):
    extra = int(os.environ["EXTRA_SLOT"])
    tb, got = await exercise(dut, True)
    expected = VALUES if extra else (0xA5, 0x00, 0x5A)
    assert got == [frame(b) for b in expected]
    assert [word for _, tag, word in tb.loads if tag == DATA] == [frame(b) for b in expected]
    assert tb.log[-1]["ovr"] == int(not extra)


@cocotb.test()
async def test_1mbaud_full_still_rejects_release_edge(dut):
    extra = int(os.environ["EXTRA_SLOT"])
    tb, got = await exercise(dut, False)
    expected = (0xA5, 0x00, 0x5A) if extra else (0xA5, 0x5A)
    assert got == [frame(b) for b in expected]
    assert tb.log[-1]["ovr"] == 1
