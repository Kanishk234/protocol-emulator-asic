"""programs/hdlc.trw when the other side sends flags all the time, also while the chip is loaded (BUGS #210)."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import TAGS, load, start
from protomodels import hdlc

BAUD = 500_000
PERIOD = 50_000_000 // BAUD


@cocotb.test()
async def test_frames_after_flags_from_before_the_load(dut):
    p = await start(dut, ui=0)
    frames, sent = [[0x12, 0x34], [0x56, 0x78, 0x9A], [0xBC]], []

    async def line():
        bits = iter(())
        while True:
            bit = next(bits, None)
            if bit is None:                             # the line is never idle
                bits = iter(sent.pop(0) if sent else hdlc.FLAG)
                continue
            p.set_ui(0, bit)
            await ClockCycles(dut.clk, PERIOD)

    task = cocotb.start_soon(line())
    await load(p, "hdlc", BAUD=BAUD)
    want = []
    for frame in frames:
        fcs = hdlc.fcs16(frame) ^ 0xFFFF
        data = [*frame, fcs & 0xFF, fcs >> 8]
        sent.append(hdlc.FLAG + hdlc.stuff(hdlc.bits_of(data)) + hdlc.FLAG)
        want += [(TAGS["DATA"], byte) for byte in data] + [(TAGS["EVENT"], 0)]
    for _ in range(150):
        await p.poll()
        if len(p.outq) >= len(want):
            break
    task.cancel()
    assert p.outq == want
