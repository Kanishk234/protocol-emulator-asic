"""Mixed native pin traffic; real legacy HOST_OUT SPI polling, not model FIFO.

Run it with the chip's settings (fence on U1) and with the extra slot on U0 as well.
The declared configuration is recorded; if VPI exposes the parameters, audit
their values. Separate P2/P6 directed tests must verify the elaboration as well.
"""
import json
import os

import cocotb
from cocotb.triggers import FallingEdge, ReadOnly
from chiplib import HM, S, Wire, load_sequence, start
from kernels.envelope_mixed import (CASES, CORE_HZ, UART_BYTES, check_i2c,
    check_uart, controller, image, uart_schedule)
from protomodels import uart


def selected(dut):
    config = tuple(int(os.environ.get(name, usual)) for name, usual in
                   (('RX_EXTRA_SLOT_UNIT', '-1'), ('RX_EVENT_FENCE_UNIT', '1')))
    assert config in ((-1, 1), (0, 1)), config
    verified = []
    for name, want in zip(('RX_EXTRA_SLOT_UNIT', 'RX_EVENT_FENCE_UNIT'), config):
        obj = getattr(dut, name, None)
        if obj is not None:
            value = obj.value
            got = value.to_signed() if hasattr(value, 'to_signed') else int(value)
            if got == 0xFFFFFFFF:
                got = -1
            assert got == want, (name, got, want)
            verified.append(name)
    return config, verified


@cocotb.test()
@cocotb.parametrize(case_id=[case.case_id for case in CASES])
async def test_native_mixed_uart_i2c(dut, case_id):
    case = next(c for c in CASES if c.case_id == case_id)
    config, observed_parameters = selected(dut)
    pins = await start(dut, ui=1, uio=0xFF)
    for addr, words in load_sequence(image()):
        await pins.write(addr, words)
    ctrl = controller(case)
    starts, data, wave = uart_schedule(case)
    def environment(uo, outputs, enables, bus):
        assert not (outputs & enables & 1), 'target drove SDA high'
        assert not (enables & 2), 'target drove SCL'
        scl, sda = ctrl.step(bus >> 1 & 1, bus & 1)
        return {0: wave[wire.clocks] if wire.clocks < len(wave) else 1}, {0: sda, 1: scl}

    wire = Wire(pins, environment, {'uart': lambda *_: pins.ui & 1})
    chip = dut.u_chip
    unit = chip.g_unit[0]
    producer_id = S.FABRIC_PRODUCERS.index('U0.rx')
    host_id = S.FABRIC_CONSUMERS.index('HOST_OUT')
    offers, accepted, published, takes, delivered, polls = [], [], [], [], [], []
    async def monitor():
        while True:
            await FallingEdge(dut.clk)
            await ReadOnly()
            clock = wire.clocks
            if int(unit.u_unit.u_rx.emit.value):
                offers.append(clock)
            if int(unit.rx_load.value) and int(unit.rx_free.value):
                accepted.append((clock, (int(unit.rx_tag.value), int(unit.rx_data.value))))
            if int(chip.p_load.value) >> producer_id & 1:
                published.append(clock)
            if int(chip.take.value) >> host_id & 1:
                takes.append(clock)
    task = cocotb.start_soon(monitor())
    try:
        limit = 40 * case.period * 10 + len(wave) + 1000
        while wire.clocks < limit:
            before = wire.clocks
            value = await pins.pop()
            after = wire.clocks
            polls.append((before, after))
            if value is not None:
                delivered.append((after, value))
            if ctrl.done() and wire.clocks > len(wave) + 2000:
                break
        else:
            raise AssertionError('mixed peer/host drain timed out')
        assert await pins.pop() is None, 'unexpected trailing UART token'
        flags = await pins.read(HM['unit_flags'], 2)
        assert flags == [0, 0], flags
        assert uart.decode(wire.rec['uart'], 50) == [(b, True) for b in data]
        assert len(offers) == len(data) == len(published) == len(takes)
        latency = check_uart(accepted, delivered, len(offers), 0, UART_BYTES)
        assert all(o <= a <= p <= t <= d for o, (a, _), p, t, (d, _) in
                   zip(offers, accepted, published, takes, delivered)), (offers, accepted, published, takes, delivered)
        setup = check_i2c(ctrl)
        result = dict(case_id=case_id, backend=cocotb.SIM_NAME, config_requested=config,
                      observed_parameters=observed_parameters, core_hz=CORE_HZ,
                      i2c_period_clocks=case.period, i2c_high_clocks=case.high,
                      uart_bit_clocks=50, uart_start_clocks=starts, offered=len(offers),
                      accepted=accepted, delivered=delivered, rejected=0, missing=0,
                      duplicate=0, reordered=0, publish_clocks=published, host_take_clocks=takes,
                      admission_to_delivery_clocks=latency, max_poll_transaction_clocks=max(b-a for a,b in polls),
                      i2c_log=ctrl.log, i2c_bus_edges=ctrl.bus_edges, i2c_ack_min_sampled_setup_clocks=setup, flags=flags)
        dut._log.info('ENVELOPE_MIXED %s', json.dumps(result, sort_keys=True))
    finally:
        wire.stop()
        task.cancel()
