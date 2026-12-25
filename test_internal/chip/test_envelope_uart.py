"""Native replay of the frozen UART #12 RX clock-offset roster.

Run via the chip Makefile with COCOTB_TEST_MODULES=test_envelope_uart.
Unlike the tripsim direct host FIFO, native host service polls serial SPI at
the maintained chiplib cadence. Record the poll interval and actual observed
window; these are sparse wire-timing cases, not host throughput qualification.
The pad stimulus is synchronous to a falling edge via Wire (whole-clock
offsets only). This is not an electrical or asynchronous clock-domain test.
"""

import json

import cocotb

from chiplib import HM, Wire, load, start
from kernels.tests.test_envelope_uart import (
    BAUD, DRAIN_CLOCKS, NOMINAL_CPB, PAYLOAD, POST_DRAIN_CLOCKS, RECOVERY,
    ROWS, assess, sparse_wave,
)
from protomodels import uart


async def stage(pins, wave, cpb, expected_wire):
    levels = iter(wave)
    wire = Wire(pins, lambda *_: ({0: next(levels, 1)}, None),
                {"rx": lambda uo, bus: pins.ui & 1})
    polls = []
    try:
        # Continue polling even when host_out count first matches: a duplicate
        # or stale response in the bounded tail must be visible to the oracle.
        cutoff = len(wave) + DRAIN_CLOCKS + POST_DRAIN_CLOCKS
        while wire.clocks < cutoff:
            before = wire.clocks
            await pins.poll()
            polls.append(wire.clocks - before)
        for _ in range(2):
            before = wire.clocks
            await pins.poll()
            polls.append(wire.clocks - before)
        flags = await pins.read(HM["unit_flags"], 4)
        observed = list(pins.outq)
        pins.outq.clear()
        assert uart.decode(wire.rec["rx"], cpb) == expected_wire, "bad test stimulus"
        return observed, flags, dict(observed_clocks=wire.clocks,
                                     max_poll_clocks=max(polls), polls=len(polls))
    finally:
        wire.stop()


@cocotb.test()
@cocotb.parametrize(index=list(range(len(ROWS))))
async def test_native_uart_clock_offset(dut, index):
    row = ROWS[index]
    pins = await start(dut, ui=1)
    await load(pins, "uart", BAUD=BAUD)
    wave = sparse_wave(PAYLOAD, row.cpb, row.phase, row.bad_stop)
    offered, before, burst_window = await stage(
        pins, wave, row.cpb,
        [(b, not (row.bad_stop and i == 1)) for i, b in enumerate(PAYLOAD)],
    )
    recovery, after, recovery_window = await stage(
        pins, sparse_wave(RECOVERY, NOMINAL_CPB), NOMINAL_CPB,
        [(b, True) for b in RECOVERY],
    )
    result = assess(row, offered, recovery, before, after)
    result.update(backend=cocotb.SIM_NAME, service="chiplib physical-host SPI polling",
                  burst_window=burst_window, recovery_window=recovery_window)
    dut._log.info("UART_ENVELOPE %s", json.dumps(result, sort_keys=True))
    assert result["recovery_exact"], result
    if row.normative:
        assert result["classification"] == "PASS", result
