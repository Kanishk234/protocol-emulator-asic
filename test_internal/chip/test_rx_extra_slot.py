"""Native selected-unit U1 + generated fabric + stock SPI HOST_OUT. 1 Mbaud."""
import os

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly
from chiplib import HM, TAGS, S, Wire, load_sequence, start, tripc
from protomodels import uart

PROGRAM = """program direct_uart
pin U1: pin_a=ui0 rxmode=shift_rx nbits=10 period=50 idle=1
connect HOST_OUT <- U1.rx
lane L0:
    r0 = 0
"""
FIRST, SECOND = 0x53, 0xAC
def raw_word(b):
    return 0x200 | b << 1
P = S.FABRIC_PRODUCERS.index("U1.rx")
H = S.FABRIC_CONSUMERS.index("HOST_OUT")


async def replay(dut, enter_at=None):
    p = await start(dut, ui=1, clock=enter_at is None)
    image, _ = tripc.compile_text(PROGRAM)
    for addr, words in load_sequence(image):
        await p.write(addr, words)
    wave = uart.encode((FIRST, SECOND), 50)
    levels = iter(wave)
    wire = Wire(p, lambda *_: ({0: next(levels, 1)}, None), {})
    offers, takes, publishes = [], [], []
    n = 0
    c = dut.u_chip
    unit = c.g_unit[1].u_unit

    async def observe():
        nonlocal n
        while True:
            await FallingEdge(dut.clk)
            await ReadOnly()
            if int(unit.u_rx.emit.value):
                offers.append(n)
            if (int(c.take.value) >> H) & 1:
                takes.append(n)
            if (int(c.p_load.value) >> P) & 1:
                publishes.append(n)
            n += 1

    watcher = cocotb.start_soon(observe())
    try:
        await ClockCycles(dut.clk, enter_at if enter_at is not None else len(wave) + 32)
        enter = n
        first = await p.pop()
        second = await p.pop()
        flags, = await p.read(HM["unit_flags"] + 1)
        assert first == (TAGS["DATA"], raw_word(FIRST))
        assert len(offers) == 2 and offers[1] - offers[0] == 500, offers
        return offers, takes, publishes, enter, second, flags
    finally:
        wire.stop()
        watcher.cancel()


@cocotb.test()
async def test_uart_aligned_host_take_and_rx_offer(dut):
    extra = int(os.environ["RX_EXTRA_SLOT_UNIT"]) == 1
    offers, takes, _, enter, _, _ = await replay(dut)
    # The wait is counted from the first rising edge; observe counts falling edges.
    target = offers[1] - (takes[0] - enter) + 1
    offers, takes, published, _, second, flags = await replay(dut, target)
    assert takes[0] == offers[1], (offers, takes, target)
    if extra:
        assert second == (TAGS["DATA"], raw_word(SECOND))
        assert published == [offers[0], offers[1] + 1]
        assert flags == 0
    else:
        assert second is None
        assert published == [offers[0]]
        assert flags == 1
    dut._log.info("P2_UART_SITE extra=%d offers=%s takes=%s published=%s flags=%d",
                  extra, offers, takes, published, flags)
