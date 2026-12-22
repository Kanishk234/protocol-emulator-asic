"""Exercise the CLKGEN stretch state on each physical pin-unit instance."""

from itertools import groupby

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, S, TAGS, Wire, start
from host import load_sequence
from tripc.compiler import compile_text


@cocotb.test()
async def stretch_delays_second_clock_pulse(dut):
    statements = ["program stretch_all_units"]
    for unit in range(4):
        statements.extend((
            f"pin U{unit}: pin_a=uio{unit} txmode=clkgen od=true idle=1 stretch=true period=16641/256",
            f"own uio{unit} U{unit}",
            f"connect U{unit}.tx <- HOST_IN accept=CTRL",
        ))
    host = await start(dut, uio=0xFF)
    for address, words in load_sequence(compile_text("\n".join(statements) + "\n")[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])
    samples = [[] for _ in range(4)]
    release_at = [None] * 4

    def environment(_uo, _out, oe, _bus):
        levels = {}
        for unit, trace in enumerate(samples):
            driven = bool(oe & (1 << unit))
            if trace and trace[-1] and not driven and release_at[unit] is None:
                release_at[unit] = len(trace) + 20
            levels[unit] = int(release_at[unit] is None or len(trace) >= release_at[unit])
            trace.append(driven)
        return {}, levels

    wire = Wire(host, environment, {})
    try:
        await host.push((S.PIN_CMD["CLK"] << 12) | 2, TAGS["CTRL"])
        await ClockCycles(dut.clk, 512)
    finally:
        wire.stop()

    for unit, trace in enumerate(samples):
        phases = [(driven, sum(1 for _ in run)) for driven, run in groupby(trace)]
        assert [driven for driven, _ in phases] == [False, True, False, True, False], (unit, phases)
        assert phases[1][1] in (32, 33) and phases[3][1] in (32, 33), (unit, phases)
        assert 52 <= phases[2][1] <= 57, (unit, phases)
    assert await host.read(HM["unit_flags"], 4) == [0] * 4
