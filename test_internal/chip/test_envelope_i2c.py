"""Native-pin replay of the frozen adjacent I2C recovery case contract.

The chip:      make COCOTB_TEST_MODULES=test_envelope_i2c SIM=icarus
Without fence: make COCOTB_TEST_MODULES=test_envelope_i2c SIM=icarus \
                   RX_EVENT_FENCE_UNIT=-1 RX_EXTRA_SLOT_UNIT=-1 SIM_BUILD=sim_build/no_fence
Use a separate build directory for each backend and elaboration configuration.
No assertion is a claim of electrical timing, FPGA operation, or target stretch.
"""
import os

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import Wire, load, start
from host import HM
from kernels.tests.test_envelope_i2c import DEFAULT_CASES, NO_FENCE_CASES, RecoveryProbe, classify


def selected_cases(dut):
    fence = int(os.environ.get('RX_EVENT_FENCE_UNIT', '1'))
    extra = int(os.environ.get('RX_EXTRA_SLOT_UNIT', '-1'))
    assert (fence, extra) in ((1, -1), (-1, -1)), 'unsupported elaboration for this lane'
    # Most backends expose integer top-level parameters. Match where available;
    # runner must still pass the same recorded build parameters and environment.
    for name, expected in (('RX_EVENT_FENCE_UNIT', fence), ('RX_EXTRA_SLOT_UNIT', extra)):
        handle = getattr(dut, name, None)
        if handle is not None:
            observed = int(handle.value)
            if observed == 0xFFFFFFFF:
                observed = -1
            assert observed == expected, (name, observed, expected)
    return (DEFAULT_CASES if fence == 1 else NO_FENCE_CASES), fence


@cocotb.test()
async def test_native_i2c_adjacent_envelope(dut):
    cases, fence = selected_cases(dut)
    failures = []
    for index, case in enumerate(cases):
        p = await start(dut, uio=0xFF, clock=index == 0)
        await load(p, case.program)
        ctrl = RecoveryProbe(case)
        errors = []

        def environment(uo, outputs, enables, bus):
            scl, sda = bus >> 1 & 1, bus & 1
            ctrl.observe(scl, sda, outputs, enables)
            if not errors:
                try:
                    scl, sda = ctrl.step(scl, sda)
                except AssertionError as exc:
                    errors.append('controller assertion: ' + str(exc))
            return {}, {0: sda, 1: scl}

        wire = Wire(p, environment, {})
        try:
            # Bounded completion independent of the previous outcome. An
            # exploratory timeout is recorded as FAIL, never marked supported.
            for _ in range((case.period * 1600 + 10_000) // 100):
                if ctrl.done() or errors:
                    break
                await ClockCycles(dut.clk, 100)
        finally:
            wire.stop()
        flags = await p.read(HM['unit_flags'], 4)
        if any(flags):
            errors.append('unit status flags: ' + str(flags))
        try:
            classify(case, ctrl, flags, f'{cocotb.SIM_NAME}:fence={fence}:extra=-1',
                     '; '.join(errors) if errors else None)
        except AssertionError as exc:
            failures.append((case.name, str(exc)))
    assert not failures, failures
