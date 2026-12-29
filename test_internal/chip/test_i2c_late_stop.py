"""An I2C controller that stops, or starts again, before the last bit of a byte (BUGS.md, "late-byte STOP").

The chip clears its half-received word at START and STOP. With RX_EVENT_FENCE_UNIT = 1 it also drops an answer that
is still waiting to go out. Without it, the simple targets miss the next address.
"""

import os

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import Wire, load, start
from protomodels.i2c_memory import MemoryController

SPEEDS = {500: 250, 125: 60, 50: 13}                         # clocks per bit: clocks high
PERIODS = [int(p) for p in os.environ.get("LATE_PERIODS", "500,125,50").split(",")]
FENCED = int(os.environ.get("RX_EVENT_FENCE_UNIT", "1")) == 1


class LateStop(MemoryController):
    def __init__(self, period, high, bits, restart):
        super().__init__(period, high)
        self.bits, self.restart, self.acks = bits, restart, []

    def _run(self):
        yield from self._hold(200)
        yield from self._start()
        for bit in range(7, 7 - self.bits, -1):
            yield from self._bit(0xA0 >> bit & 1)
        if self.restart:
            yield from self._restart()
        else:
            yield from self._stop()
            yield from self._hold(500)
            yield from self._start()
        for i in range(3):
            if i:
                yield from self._start()
            self.acks.append(bool((yield from self._send(0xA0))))
            yield from self._stop()
            yield from self._hold(500)


async def next_address_is_answered(dut, program):
    first, results = True, {}
    for period in PERIODS:
        high = SPEEDS[period]
        if period == 50 and program == "uart_spi_i2c":
            continue
        for bits in (1, 4, 6, 7):
            for restart in (False, True):
                p = await start(dut, ui=1 << 2 | 1, uio=0xFF, clock=first)
                first = False
                await load(p, program)                       # running before the bus moves
                c = LateStop(period, high, bits, restart)
                wire = Wire(p, lambda uo, uout, uoe, bus: ({}, dict(zip((1, 0), c.step(bus >> 1 & 1, bus & 1)))), {})
                for _ in range(400):
                    if c.done():
                        break
                    await ClockCycles(dut.clk, 200)
                wire.stop()
                assert c.done(), (period, bits, restart)
                results[period, bits, "restart" if restart else "stop"] = c.acks
    missed = {case: acks for case, acks in results.items() if acks != [True] * 3}
    dut._log.info("LATE_STOP %s fence=%s cases=%d missed=%s", program, FENCED, len(results), missed)
    if FENCED or program == "i2c_target_eeprom_guard":
        assert not missed, missed
    else:
        assert missed and all(bits == 7 and acks[1:] == [True, True] for (_, bits, _), acks in missed.items()), missed


@cocotb.test()
async def late_target(dut):
    await next_address_is_answered(dut, "i2c_target")


@cocotb.test()
async def late_memory(dut):
    await next_address_is_answered(dut, "i2c_target_eeprom")


@cocotb.test()
async def late_guarded(dut):
    await next_address_is_answered(dut, "i2c_target_eeprom_guard")


@cocotb.test()
async def late_monitor(dut):
    await next_address_is_answered(dut, "edid_monitor")


@cocotb.test()
async def late_three(dut):
    await next_address_is_answered(dut, "uart_spi_i2c")
