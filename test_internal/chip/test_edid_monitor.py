"""programs/edid_monitor.trw through the chip's pads: a simulated PC asks "who are you?" as over HDMI.

DDC is I2C at up to 100 kHz. The answer is checked against the EDID rules here, not only against tools/host/edid.py.
"""

import cocotb

from chiplib import HM, Wire, hex_bytes, load, sigrok, start, write_vcd
from host.edid import edid
from protomodels.i2c_memory import MemoryController


def describe(data):
    """Name and first video mode, from the bytes alone. Raises on a block that a PC would reject."""
    assert len(data) == 128 and data[:8] == [0, 255, 255, 255, 255, 255, 255, 0] and sum(data) % 256 == 0
    word = data[8] << 8 | data[9]
    blocks = [data[i:i + 18] for i in (54, 72, 90, 108)]
    name = next(bytes(b[5:]).split(b"\n")[0].decode() for b in blocks if b[:4] == [0, 0, 0, 0xFC])
    d = blocks[0]
    across, blank_x = d[2] | (d[4] >> 4) << 8, d[3] | (d[4] & 15) << 8
    down, blank_y = d[5] | (d[7] >> 4) << 8, d[6] | (d[7] & 15) << 8
    rate = (d[0] | d[1] << 8) * 10_000 / ((across + blank_x) * (down + blank_y))
    return "".join(chr(64 + (word >> s & 31)) for s in (10, 5, 0)), name, across, down, round(rate)


async def plug_in(dut, cpb, name, ask):
    p = await start(dut, uio=0xFF)
    await load(p, "edid_monitor", run=False)
    pc = MemoryController(cpb)
    pc.idle(500)
    ask(pc)
    wire = Wire(p, lambda uo, uout, uoe, bus: ({}, dict(zip((1, 0), pc.step(bus >> 1 & 1, bus & 1)))),
                {"scl": lambda uo, bus: bus >> 1 & 1, "sda": lambda uo, bus: bus & 1})
    await p.write(HM["run"], [3])
    for _ in range(4000):
        if pc.done():
            break
        await p.poll()
    assert pc.done(), "the PC did not finish"
    flags = await p.read(HM["unit_flags"], 4)
    wire.stop()
    assert flags == [0] * 4, flags
    write_vcd(name, wire.rec)
    return pc, [entry[1] for entry in pc.log if entry[0] == "R"], {e[1]: e[2] for e in pc.log if e[0] == "W"}


@cocotb.test()
async def pc_reads_the_whole_identity(dut):
    """One 128-byte read at 100 kHz, after two questions that a plain screen must refuse."""
    def ask(pc):
        pc.write(0x30, [0])                                  # E-DDC segment
        pc.write(0x37, [0x51])                               # monitor controls
        pc.random_read(0x50, 0, 128)

    pc, data, acks = await plug_in(dut, 500, "edid_full.vcd", ask)
    assert not acks[0x30 << 1] and not acks[0x37 << 1] and acks[0x50 << 1]
    assert describe(data) == ("TRW", "TRIPWIRE", 1280, 720, 60), data
    assert data == edid()
    out = sigrok("edid_full.vcd", "i2c:scl=scl:sda=sda", "i2c")
    if out is not None:
        assert hex_bytes(out, "Data read: ") == data


@cocotb.test()
async def pc_reads_in_pieces_and_cannot_write(dut):
    """Header first, then blocks from any address. A write must change nothing."""
    def ask(pc):
        pc.random_read(0x50, 0, 8)
        pc.write(0x50, [72, 0xAA, 0x55])
        pc.random_read(0x50, 72, 18)
        pc.random_read(0x50, 126, 4)                         # past the end: starts over
        pc.read(0x50, 2)                                     # goes on from there

    _, data, _ = await plug_in(dut, 500, "edid_parts.vcd", ask)
    e = edid()
    assert data == e[:8] + e[72:90] + e[126:] + e[:2] + e[2:4], data
