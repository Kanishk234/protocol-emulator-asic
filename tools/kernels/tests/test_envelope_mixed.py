"""Finite mixed UART/I2C model-only witnesses with an explicit drain premise."""
import json

import pytest
import tripc
from kernels.envelope_mixed import (CASES, CORE_HZ, MODEL_DRAIN_CLOCKS,
    MODEL_OVERLOAD_DRAIN_AFTER, UART_BYTES, UART_RECOVERY, check_i2c, check_uart,
    controller, image, raw_word, uart_schedule)
from tripsim import Chip


def replay(case, overload=False):
    # A one-entry model host FIFO is explicit; this is not SPI host transport.
    chip = Chip(lanes=2, fire_period=1, host_fifo_depth=1)
    chip.settle_inputs(ui=1, uio=0xFF)
    tripc.load(chip, image())
    ctrl = controller(case)
    starts, data, wave = uart_schedule(case, recovery=overload)
    expected = (UART_BYTES[:2] + (UART_RECOVERY,)) if overload else UART_BYTES
    prod = chip.fabric.producers['U1.rx']
    accepted, delivered = [], []
    for clock in range(40 * case.period * 10 + len(wave) + 1000):
        _, outputs, enables = chip.outputs()
        assert not (outputs & enables & 1), 'target drove SDA high'
        assert not (enables & 2), 'target drove SCL'
        scl = ctrl.scl
        sda = int(ctrl.sda and not (enables & 1 and not outputs & 1))
        chip.uio_in = 0xFC | scl << 1 | sda
        chip.ui_in = wave[clock] if clock < len(wave) else 1
        previous = prod.loads
        chip.step()
        if prod.loads != previous:
            assert prod.loads == previous + 1
            accepted.append((clock, (prod.tag, prod.data)))
        ctrl.step(scl, sda)
        drain = not overload or clock >= MODEL_OVERLOAD_DRAIN_AFTER
        if drain and clock % MODEL_DRAIN_CLOCKS == 0 and chip.host_out:
            delivered.append((clock, chip.host_out.popleft()))
        if ctrl.done() and clock >= len(wave) + 3 * MODEL_DRAIN_CLOCKS:
            break
    else:
        pytest.fail('mixed scenario did not drain and finish')
    rejected = chip.pins[1].stats['overruns']
    assert rejected == (2 if overload else 0)
    assert bool(chip.pins[1].flags['OVERRUN']) == overload
    assert not any(chip.pins[0].flags.values()), chip.pins[0].flags
    assert not chip.host_out
    assert not chip.fabric.ports['HOST_OUT'].avail()
    latency = check_uart(accepted, delivered, len(data), rejected, expected,
                         exact_offer=not overload)
    ack_setup = check_i2c(ctrl)
    return dict(case_id=case.case_id + ('-overload' if overload else ''), backend='tripsim',
                core_hz=CORE_HZ, i2c_period_clocks=case.period, i2c_high_clocks=case.high,
                uart_bit_clocks=50, uart_start_clocks=starts, model_fifo_depth=1,
                model_drain_clocks=MODEL_DRAIN_CLOCKS, model_pause_until=(MODEL_OVERLOAD_DRAIN_AFTER if overload else 0),
                offered=len(data), accepted=accepted, rejected=rejected, delivered=delivered,
                missing=rejected, duplicate=0, reordered=0, admission_to_delivery_clocks=latency,
                i2c_log=ctrl.log, i2c_bus_edges=ctrl.bus_edges, i2c_ack_min_sampled_setup_clocks=ack_setup,
                uart_flags=chip.pins[1].flags, i2c_flags=chip.pins[0].flags)


@pytest.mark.parametrize('case', CASES, ids=lambda case: case.case_id)
def test_mixed_nominal(case):
    print('ENVELOPE_MIXED ' + json.dumps(replay(case), sort_keys=True))


def test_mixed_bounded_overload_and_recovery():
    print('ENVELOPE_MIXED ' + json.dumps(replay(CASES[0], overload=True), sort_keys=True))


@pytest.mark.parametrize('mutation', ['corrupt', 'delete', 'duplicate', 'reorder', 'hide-reject'])
def test_independent_mixed_ledger_rejects_mutation(mutation):
    accepted = [(1, raw_word(0x53)), (3, raw_word(0xAC))]
    delivered = [(2, raw_word(0x53)), (4, raw_word(0xAC))]
    offered, rejected = 2, 0
    check_uart(accepted, delivered, offered, rejected, UART_BYTES[:2])
    if mutation == 'corrupt': delivered[1] = (4, raw_word(0xAD))
    if mutation == 'delete': delivered.pop()
    if mutation == 'duplicate': delivered.append((5, raw_word(0xAC)))
    if mutation == 'reorder': delivered = [(2, raw_word(0xAC)), (4, raw_word(0x53))]
    if mutation == 'hide-reject': offered = 3
    with pytest.raises(AssertionError):
        check_uart(accepted, delivered, offered, rejected, UART_BYTES[:2])
