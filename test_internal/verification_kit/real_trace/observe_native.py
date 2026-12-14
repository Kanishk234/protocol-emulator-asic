"""Observe the original L1 channel harness without changing its independent scoreboard."""
import json
import platform
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

from fabric_workload import CASES, CLOCKS, PORTS, stimulus
from test_chan import Harness, CONS, HOST_IN, bits

IDX = {key: CONS.index(name) for key, name in PORTS.items()}


def snap(dut):
    val = lambda name: int(getattr(dut, name).value)
    return dict(free=bool(bits(val("free"), HOST_IN)),
                head={k: bits(val("head"), i, 18) if bits(val("avail"), i) else None
                      for k, i in IDX.items()},
                drops={k: bits(val("dropped"), i, 8) for k, i in IDX.items()})


async def observe(dut):
    rows = []
    for n in range(CLOCKS):
        await FallingEdge(dut.clk)
        await ReadOnly()
        pre = snap(dut)
        req = int(dut.load_req.value)
        request = bits(int(dut.tok_in.value), HOST_IN, 18) if bits(req, HOST_IN) else None
        takes = {k: bool(bits(int(dut.take.value), i)) for k, i in IDX.items()}
        accepted = bool(bits(int(dut.load.value), HOST_IN))
        await RisingEdge(dut.clk)
        await ReadOnly()
        rows.append(dict(cycle=n, pre=pre, request=request, take=takes,
                         accepted=accepted, post=snap(dut)))
    return rows


@cocotb.test()
async def observe_drained_routes(dut):
    runtime = dict(cocotb=cocotb.__version__, python=platform.python_version(),
                   simulator=cocotb.SIM_NAME, simulator_version=cocotb.SIM_VERSION)
    Path("runtime.json").write_text(json.dumps(runtime, indent=2)+"\n")
    cases = {}
    for case, (mode, late) in CASES.items():
        if cases:
            await FallingEdge(dut.clk)  # leave ReadOnly before resetting the next case
        harness = await Harness.start(dut, clock=not cases)
        await harness.connect(IDX["fast"], HOST_IN)
        await harness.connect(IDX["late"], HOST_IN, tap=mode == "tap")
        reading = cocotb.start_soon(observe(dut))
        for n in range(CLOCKS):
            offer, takes = stimulus(n, late)
            await harness.clock(load={} if offer is None else {HOST_IN: offer},
                                take=sum(1 << IDX[k] for k, requested in takes.items() if requested))
        cases[case] = await reading
    Path("samples.json").write_text(json.dumps(cases, indent=2) + "\n")
