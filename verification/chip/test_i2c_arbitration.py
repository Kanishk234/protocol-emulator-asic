"""Write-side arbitration on the unchanged chip, through host and bus pins only."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import ROOT, S, start, load, Wire, write_vcd, sigrok

RESULTS=[]


from i2c_arbitration_reference import Rival

ROOT=Path(__file__).resolve().parents[2]
INPUTS=sorted(set(str(p.relative_to(ROOT)) for folder in ["src","tools","macro"]
    for p in (ROOT/folder).rglob("*") if p.is_file() and p.suffix in [".v",".vh",".py"]))
INPUTS += ["programs/i2c_controller_arbitration.trw","spec/tripwire.yaml",
    "test_internal/chip/chiplib.py","test_internal/chip/tb_chip.v",
    "test_internal/chip/tb_chip_gl.v","test_internal/chip/Makefile",
    "test_internal/chip/i2c_arbitration_reference.py","test_internal/chip/test_i2c_arbitration.py"]
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
@cocotb.parametrize(period=[500,124],loss_bit=list(range(8)))
async def test_arbitration_release_and_recovery(dut,period,loss_bit):
    p=await start(dut,uio=255)
    await load(p,'i2c_controller_arbitration',PERIOD=period)
    peer=Rival(loss_bit,period)
    w=Wire(p,peer.step,{'sda':lambda u,b:b&1,'scl':lambda u,b:b>>1&1})
    await p.push(0,S.TAGS['EVENT'])
    await p.push(255,S.TAGS['DATA'])
    for _ in range(100):
        token=await p.pop()
        if token is not None:break
    assert token==(S.TAGS['ERR'],1),(period,loss_bit,token)
    assert peer.falls==loss_bit+1,(loss_bit,peer.falls)
    # Queue the next START while the winner still owns the bus. It must wait.
    peer.phase='continue'
    await p.push(0,S.TAGS['EVENT'])
    for _ in range(100):
        if peer.phase=='done':break
        await ClockCycles(dut.clk,period)
    assert peer.phase=='done' and peer.checked>=(10-loss_bit)*period
    target=peer.target
    await p.push(0xA0,S.TAGS['DATA'])
    await p.push(0x5A,S.TAGS['DATA'])
    await p.push(0x8000,S.TAGS['EVENT'])
    for _ in range(100):
        await p.poll()
        if target.log and target.log[-1]==('STOP',) and len(p.outq)==2:break
    await ClockCycles(dut.clk,period)
    w.stop()
    assert target.received==[0x5A],target.log
    assert p.outq==[(S.TAGS['DATA'],0)]*2,p.outq
    path=Path(os.environ['TRIPWIRE_I2C_ARBITRATION_RESULT']).with_name(f'i2c_retry_{period}_{loss_bit}.vcd')
    events=[]
    for t in range(1,len(w.rec['scl'])):
        if w.rec['scl'][t-1] and w.rec['scl'][t] and w.rec['sda'][t-1]!=w.rec['sda'][t]:
            events.append((t,'STOP' if w.rec['sda'][t] else 'START'))
    assert [kind for _,kind in events]==['START','STOP','START','STOP'],events
    free_clocks=events[2][0]-events[1][0]
    assert free_clocks>=period,('tBUF',period,loss_bit,free_clocks)
    write_vcd(path,w.rec)
    decoded=sigrok(path,'i2c:scl=scl:sda=sda','i2c')
    assert decoded is not None and 'Data write: 5A' in decoded,decoded
    RESULTS.append(dict(period=period,loss_bit=loss_bit,loss_tag='ERR',loss_data=1,
        winner_clocks_checked=peer.checked,recovery_byte=0x5A,bus_free_clocks=free_clocks,
        vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))


@cocotb.test(stage=99)
async def test_accept_arbitration_matrix(dut):
    assert {(r['period'],r['loss_bit']) for r in RESULTS}=={(p,b) for p in [500,124] for b in range(8)}
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}
    result=dict(cases=RESULTS,source_sha256=HASHES,gate_level=os.environ.get('GATES')=='yes',
        scope='Write-side loss on each data bit; stay released through winning byte, '
            'STOP/tBUF and queued START recovery. One outstanding write byte; no reads '
            'or repeated START in this separate image. No exact SCL-rate or full '
            'multi-controller clock synchronization claim.',phase4_gate_complete=False)
    if result['gate_level']:
        result['netlist_sha256']=hashlib.sha256(Path(os.environ['NETLIST']).read_bytes()).hexdigest()
    Path(os.environ['TRIPWIRE_I2C_ARBITRATION_RESULT']).write_text(json.dumps(result,indent=2)+'\n')
