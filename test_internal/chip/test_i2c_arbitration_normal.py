"""Normal write, NACK and stretched-clock paths of the arbitration firmware."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import S, start, load, Wire, write_vcd, sigrok
from host import HM
from protomodels.i2c import I2CTarget
import test_i2c_arbitration as baseline

ROOT = Path(__file__).resolve().parents[2]
HASHES = dict(baseline.HASHES)
HASHES['test_internal/chip/test_i2c_arbitration_normal.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
RESULTS = []


@cocotb.test()
@cocotb.parametrize(period=[500, 124], stretch_kind=['none', 'short', 'long'], addressed=[True, False])
async def test_normal_write_nack_and_stretch(dut, period, stretch_kind, addressed):
    stretch = {'none': 0, 'short': 40, 'long': 2 * period + 7}[stretch_kind]
    pins = await start(dut, uio=255)
    await load(pins, 'i2c_controller_arbitration', PERIOD=period)
    peer = I2CTarget(0x50, stretch=stretch)
    stretched_clocks = 0

    def environment(uo, out, oe, bus):
        nonlocal stretched_clocks
        if not oe & 2 and not bus & 2:
            stretched_clocks += 1
        scl, sda = peer.step(bus >> 1 & 1, bus & 1)
        return {}, {0: sda, 1: scl}

    wire = Wire(pins, environment, {'scl': lambda u, b: b >> 1 & 1, 'sda': lambda u, b: b & 1})
    await pins.push(0, S.TAGS['EVENT'])
    for value in ([0xA0, 0x5A, 0xA5] if addressed else [0xA2]):
        await pins.push(value, S.TAGS['DATA'])
        reply = None
        for _ in range(100):
            reply = await pins.pop()
            if reply is not None:
                break
        assert reply == (S.TAGS['DATA'], 0 if addressed else 1), (period, stretch_kind, value, reply)
    await pins.push(0x8000, S.TAGS['EVENT'])
    for _ in range(100):
        if peer.log and peer.log[-1] == ('STOP',):
            break
        await ClockCycles(dut.clk, period)
    await ClockCycles(dut.clk, period)
    assert await pins.read(HM['unit_flags'], 2) == [0, 0]
    wire.stop()
    assert [event for event in peer.log if event[0] != 'ADDR'] == [('START',), ('STOP',)]
    assert peer.received == ([0x5A, 0xA5] if addressed else [])
    phases = {0: [], 1: []}
    previous, length = wire.rec['scl'][0], 0
    for scl in wire.rec['scl']:
        if scl != previous:
            phases[previous].append(length)
            previous, length = scl, 0
        length += 1
    low, high = min(phases[0]), min(phases[1][1:])
    assert low >= period // 2 and high >= period // 2, (period, stretch, low, high)
    if addressed and stretch_kind == 'long':
        assert stretched_clocks > period, stretched_clocks
    path = Path(os.environ['TRIPWIRE_I2C_NORMAL_RESULT']).with_name(
        f'i2c_normal_{period}_{stretch_kind}_{int(addressed)}.vcd')
    write_vcd(path, wire.rec)
    decoded = sigrok(path, 'i2c:scl=scl:sda=sda', 'i2c')
    assert decoded is not None
    if addressed:
        assert 'Data write: 5A' in decoded and 'Data write: A5' in decoded
    else:
        assert 'NACK' in decoded and 'Data write:' not in decoded
    RESULTS.append(dict(period=period, stretch_kind=stretch_kind, addressed=addressed,
                        low_min=low, high_min=high, stretched_clocks=stretched_clocks,
                        native_flags=[0, 0], vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        decoder_sha256=hashlib.sha256(decoded.encode()).hexdigest()))


@cocotb.test(stage=99)
async def test_accept_normal_matrix(dut):
    assert len(RESULTS) == 12
    assert {(r['period'], r['stretch_kind'], r['addressed']) for r in RESULTS} == {
        (p, s, a) for p in (500, 124) for s in ('none', 'short', 'long') for a in (True, False)}
    assert HASHES == {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in HASHES}
    result = dict(cases=RESULTS, source_sha256=HASHES, gate_level=os.environ.get('GATES') == 'yes',
                  scope='Write-side normal ACK/NACK and clock stretching at two settings; '
                  'asserted minimum low/high periods and independent decoding. '
                  'No read/repeated-START or arbitrary multi-controller clock synchronization claim.',
                  phase4_gate_complete=False)
    if result['gate_level']:
        result['netlist_sha256'] = hashlib.sha256(Path(os.environ['NETLIST']).read_bytes()).hexdigest()
    Path(os.environ['TRIPWIRE_I2C_NORMAL_RESULT']).write_text(json.dumps(result, indent=2) + '\n')
