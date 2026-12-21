"""400 kHz and 1 MHz write-side arbitration and recovery through host and bus pins."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import ROOT, S, Wire, load, sigrok, start, write_vcd
from i2c_arbitration_reference import Rival

LOW_CLOCKS = {50: 26, 125: 65}
RESULTS = []


INPUTS=sorted(set(str(p.relative_to(ROOT)) for folder in ["src","tools","macro"]
    for p in (ROOT/folder).rglob("*") if p.is_file() and p.suffix in [".v",".vh",".py"]))
INPUTS += ["programs/i2c_controller_arbitration_1mhz.trw","spec/tripwire.yaml",
    "test_internal/chip/chiplib.py","test_internal/chip/tb_chip.v",
    "test_internal/chip/tb_chip_gl.v","test_internal/chip/Makefile",
    "test_internal/chip/i2c_arbitration_reference.py","test_internal/chip/test_i2c_arbitration_1mhz.py"]
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
@cocotb.parametrize(period=list(LOW_CLOCKS), loss_bit=list(range(8)))
async def test_arbitration_release_and_recovery(dut, period, loss_bit):
    low = LOW_CLOCKS[period]
    high = period - low
    p=await start(dut,uio=255)
    await load(p, "i2c_controller_arbitration_1mhz", PERIOD=period, LOW=low)
    peer=Rival(loss_bit,period)
    drive = []
    def step(uo, out, oe, bus):
        drive.append(oe & 3)
        return peer.step(uo, out, oe, bus)

    w = Wire(p, step, {"sda": lambda u, b: b & 1, "scl": lambda u, b: b >> 1 & 1})
    await p.push(0,S.TAGS['EVENT'])
    await p.push(255,S.TAGS['DATA'])
    for _ in range(12):
        token=await p.pop()
        if token is not None:break
    assert token==(S.TAGS['ERR'],1),(period,loss_bit,token)
    assert peer.falls==loss_bit+1,(loss_bit,peer.falls)
    # Keep the winning bit asserted until the host has submitted its retry.
    # Otherwise the SPI host transaction can outlast the winner's STOP.
    await p.push(0,S.TAGS['EVENT'])
    peer.phase='continue'
    for _ in range(12):
        if peer.phase=='done':break
        await ClockCycles(dut.clk,period)
    assert peer.phase=='done' and peer.checked>=(10-loss_bit)*period
    target=peer.target
    await p.push(0xA0,S.TAGS['DATA'])
    await p.push(0x5A,S.TAGS['DATA'])
    await p.push(0x8000,S.TAGS['EVENT'])
    for _ in range(12):
        await p.poll()
        if target.log and target.log[-1]==('STOP',) and len(p.outq)==2:break
    await ClockCycles(dut.clk,period)
    w.stop()
    assert target.received==[0x5A],target.log
    assert p.outq==[(S.TAGS['DATA'],0)]*2,p.outq
    path=Path(os.environ['TRIPWIRE_I2C_ARBITRATION_1MHZ_RESULT']).with_name(f'i2c_retry_{period}_{loss_bit}.vcd')
    events=[]
    for t in range(1,len(w.rec['scl'])):
        if w.rec['scl'][t-1] and w.rec['scl'][t] and w.rec['sda'][t-1]!=w.rec['sda'][t]:
            events.append((t,'STOP' if w.rec['sda'][t] else 'START'))
    assert [kind for _,kind in events]==['START','STOP','START','STOP'],events
    free_clocks=events[2][0]-events[1][0]
    assert free_clocks>=period,('tBUF',period,loss_bit,free_clocks)
    scl = w.rec["scl"]
    loss_edges = clock_edges(scl, events[0][0], events[1][0])
    contested_edges = loss_edges[:2 * (loss_bit + 1)]
    assert len(contested_edges) == 2 * (loss_bit + 1), loss_edges
    loss_rise = contested_edges[-1]
    assert [b - a for a, b in zip(contested_edges, contested_edges[1:])] == (
        [low, high] * loss_bit + [low]
    ), contested_edges
    assert not any(drive[loss_rise:events[1][0] + 1]), ("drive after loss", loss_bit)
    retry_edges = clock_edges(scl, events[2][0], events[3][0])
    assert len(retry_edges) == 38, retry_edges
    for offset in (0, 18):
        byte_edges = retry_edges[offset:offset + 18]
        widths = [b - a for a, b in zip(byte_edges, byte_edges[1:])]
        assert widths == [low, high] * 8 + [low], byte_edges
    if period == 125:
        start_clock, stop_clock = events[2][0], events[3][0]
        assert retry_edges[0] - start_clock >= 30
        assert stop_clock - retry_edges[-1] >= 30
        assert retry_edges[-1] - retry_edges[-2] >= 65
        last_change = start_clock
        sda = w.rec["sda"]
        for clock in range(start_clock + 1, stop_clock):
            if sda[clock] != sda[clock - 1]:
                last_change = clock
            if scl[clock] and not scl[clock - 1]:
                assert clock - last_change >= 5, ("Fast-mode data setup", clock)
    write_vcd(path,w.rec)
    decoded=sigrok(path,'i2c:scl=scl:sda=sda','i2c')
    assert decoded is not None and 'Data write: 5A' in decoded,decoded
    RESULTS.append(dict(period=period,loss_bit=loss_bit,loss_tag='ERR',loss_data=1,
        winner_clocks_checked=peer.checked,recovery_byte=0x5A,bus_free_clocks=free_clocks,
        scl_low_clocks=low,scl_high_clocks=high,
        vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))


def clock_edges(scl, start, stop):
    return [clock for clock in range(start + 1, stop)
            if scl[clock] != scl[clock - 1]]


@cocotb.test(stage=99)
async def test_accept_arbitration_matrix(dut):
    assert {(r['period'],r['loss_bit']) for r in RESULTS}=={(period, bit) for period in LOW_CLOCKS for bit in range(8)}
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}
    result=dict(cases=RESULTS,source_sha256=HASHES,gate_level=os.environ.get('GATES')=='yes',
        scope='Write-side loss on each data bit; stay released through winning byte, '
            'STOP/tBUF and queued START recovery. One outstanding write byte; no reads '
            'or repeated START in this separate image. Exact intra-byte SCL cadence at 50 MHz. '
            'Unstretched clocks and a scripted winner; arbitrary multi-controller synchronization is outside scope.',phase4_gate_complete=False)
    if result['gate_level']:
        result['netlist_sha256']=hashlib.sha256(Path(os.environ['NETLIST']).read_bytes()).hexdigest()
    Path(os.environ['TRIPWIRE_I2C_ARBITRATION_1MHZ_RESULT']).write_text(json.dumps(result,indent=2)+'\n')
