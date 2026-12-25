"""Record trace.json: two small programs running on the chip's Verilog, clock by clock.

Run from test_internal/chip, inside the project's Python environment:
    PYTHONPATH=../../writeup/source/examples make COCOTB_TEST_MODULES=trace_chip SIM_BUILD=/tmp/trace_sim
"""

import json
import pathlib

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from chiplib import load_sequence, start, tripc

HERE = pathlib.Path(__file__).resolve().parent
LANE = ("in_avail fire onehot rt_take ex_slot ex_rt state rb rpc rz regs mem_en mem_addr acc_v ret mem_rdata "
        "out_valid out_tok").split()
CHIP = "slot avail uo s take p_valid".split()


async def load(p, name):
    image, _ = tripc.compile_file(HERE / f"{name}.trw")
    for addr, words in load_sequence(image, True):
        await p.write(addr, words)


async def record(dut, rec):
    chip, lane = dut.u_chip, dut.u_chip.g_lane[0].u_lane
    while True:
        await FallingEdge(dut.clk)
        await ReadOnly()
        row = {}
        for block, names in ((lane, LANE), (chip, CHIP)):
            for n in names:
                v = getattr(dut.uo_out if n == "uo" else getattr(block, n), "value")
                row[n] = int(v) if v.is_resolvable else None
        rec.append(row)


@cocotb.test()
async def trace(dut):
    out = {"hexdigit_out": []}
    p = await start(dut)
    await load(p, "hexdigit")
    for byte in (0x3C, 0x27):
        rec = []
        task = cocotb.start_soon(record(dut, rec))
        await p.push(byte)
        await ClockCycles(dut.clk, 120)
        task.cancel()
        first = next(i for i, r in enumerate(rec) if r["in_avail"] & 1)
        out.setdefault("hexdigit", rec[first:first + 30])
        await RisingEdge(dut.clk)
        out["hexdigit_out"].append(await p.pop())
    p = await start(dut, clock=False)
    await load(p, "react")
    await ClockCycles(dut.clk, 40)
    rec = []
    await RisingEdge(dut.clk)
    task = cocotb.start_soon(record(dut, rec))
    await ClockCycles(dut.clk, 3)
    p.set_ui(0, 1)
    await ClockCycles(dut.clk, 14)
    task.cancel()
    out["react"] = rec[3:11]
    (HERE / "trace.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
