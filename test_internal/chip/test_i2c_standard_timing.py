"""Sampled UM10204 timing on both controller images through actual host pins."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import S, start, load, Wire, write_vcd, sigrok
from host import HM
from protomodels.i2c import I2CTarget
from i2c_timing_reference import check_timing
import test_i2c_arbitration_normal as baseline

ROOT = Path(__file__).resolve().parents[2]
HASHES = dict(baseline.HASHES)
for name in ['programs/i2c_controller.trw', 'test_internal/chip/i2c_timing_reference.py',
             'test_internal/chip/test_i2c_standard_timing.py']:
    HASHES[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
RESULTS = []


@cocotb.test()
@cocotb.parametrize(program=['i2c_controller', 'i2c_controller_arbitration'], period=[500, 130])
async def test_two_transactions_with_fast_host(dut, program, period):
    pins = await start(dut, uio=255)
    if program == 'i2c_controller' and period == 130:
        await load(pins, program)
    else:
        await load(pins, program, PERIOD=period)
    target = I2CTarget(0x50, stretch=2 * period + 7)
    def environment(uo, out, oe, bus):
        scl, sda = target.step(bus >> 1 & 1, bus & 1)
        return {}, {0: sda, 1: scl}
    wire = Wire(pins, environment, {'scl': lambda u, b: b >> 1 & 1, 'sda': lambda u, b: b & 1})
    await pins.push(0, S.TAGS['EVENT'])
    for transaction, value in enumerate([0x5A, 0xA5]):
        for byte in [0xA0, value]:
            await pins.push(byte, S.TAGS['DATA'])
            reply = None
            for _ in range(100):
                reply = await pins.pop()
                if reply is not None:
                    break
            assert reply == (S.TAGS['DATA'], 0), (program, period, reply)
        # Deliberately avoid a software status-poll gap between these writes.
        await pins.write(HM['host_in'] + S.TAGS['EVENT'], [0x8000])
        if transaction == 0:
            await pins.write(HM['host_in'] + S.TAGS['EVENT'], [0])
    for _ in range(100):
        if len([e for e in target.log if e[0] == 'STOP']) == 2:
            break
        await ClockCycles(dut.clk, period)
    await ClockCycles(dut.clk, period)
    assert await pins.read(HM['unit_flags'], 2) == [0, 0]
    wire.stop()
    assert target.received == [0x5A, 0xA5], target.log
    minima = check_timing(wire.rec['scl'], wire.rec['sda'], period)
    path = Path(os.environ['TRIPWIRE_I2C_STANDARD_RESULT']).with_name(f'i2c_standard_{program}_{period}.vcd')
    write_vcd(path, wire.rec)
    decoded = sigrok(path, 'i2c:scl=scl:sda=sda', 'i2c')
    assert decoded is not None and 'Data write: 5A' in decoded and 'Data write: A5' in decoded
    RESULTS.append(dict(program=program, period=period, minima=minima, native_flags=[0, 0],
                        vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        decoder_sha256=hashlib.sha256(decoded.encode()).hexdigest()))


@cocotb.test(stage=99)
async def test_accept_standard_profiles(dut):
    assert len(RESULTS) == 4 and {(r['program'], r['period']) for r in RESULTS} == {
        (p, t) for p in ('i2c_controller', 'i2c_controller_arbitration') for t in (500, 130)}
    assert HASHES == {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in HASHES}
    result = dict(cases=RESULTS, source_sha256=HASHES, gate_level=os.environ.get('GATES') == 'yes',
                  scope='Sampled digital UM10204 Standard/Fast timing: low/high/cycle, '
                  'data setup, START hold, STOP setup and bus-free time across two '
                  'transactions with long stretching and back-to-back host STOP/START '
                  'writes. Analog rise/fall, pad thresholds and multi-controller '
                  'synchronization remain outside these tests.', phase4_gate_complete=False)
    if result['gate_level']:
        result['netlist_sha256'] = hashlib.sha256(Path(os.environ['NETLIST']).read_bytes()).hexdigest()
    Path(os.environ['TRIPWIRE_I2C_STANDARD_RESULT']).write_text(json.dumps(result, indent=2) + '\n')
