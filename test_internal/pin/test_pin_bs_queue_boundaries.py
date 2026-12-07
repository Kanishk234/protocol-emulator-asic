"""Native P28/P29 long JAM and SE0 queues, checked at the pad interface."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import PinTb,PAD,DATA,EVENT,ctrl,encode,enum,q8

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_bs_queue_boundaries.py','test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
    'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in [
    'trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
    'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


def config():
    return encode(txmode=enum('txmode','bitsync'),rxmode=enum('rxmode','bitsync'),
        pin_a=PAD['uo0'],pin_n=PAD['uo1'],pin_s=PAD['ui0'],rx_nbits=16,
        idle=1,oe_auto=1,period=q8(8),sampleofs=q8(6),idle_bits=1)


def finish(case,tb,before):
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_BS_QUEUE_RESULT')
    if prefix:Path(prefix+'-'+case+'.json').write_text(json.dumps(dict(case=case,
        source_sha256=before,takes=tb.takes,loads=tb.loads,pads=tb.log,
        simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION),indent=2)+'\n')


@cocotb.test()
@cocotb.parametrize(n=[3,11,16],level=[0,1])
async def test_response_jam_length_and_replacement(dut,n,level):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);samples=[]
    await tb.start(config())
    def sample_clock(tb):
        if int(dut.u_unit.g_bs.u_bs.smp.value):samples.append(tb.n)
    tb.hook=sample_clock
    # Arm the complementary level/length, then independently issue a response.
    # The response must use its own payload rather than the cached armed one.
    armed=ctrl('JAM',(n-1)<<8|(1-level)<<5|16)
    response=ctrl('JAM',(n-1)<<8|3<<6|level<<5)
    tb.send(armed,response,at=10)
    await tb.until(220)
    assert tb.takes==[(10,*armed),(11,*response)]
    # P31's post-configuration initial OE precedes normal OE_AUTO service.
    assert all(not row['aoe'] for row in tb.log if 5<=row['n']<11)
    driven=[row for row in tb.log if row['n']>=5 and row['aoe']]
    assert len(driven)==n*8,(n,level,[(r['n'],r['a']) for r in driven])
    clocks=[row['n'] for row in driven]
    assert clocks==list(range(clocks[0],clocks[0]+n*8))
    assert all(row['a']==level and row['noe'] and row['nn']==1-level for row in driven)
    assert len([clock for clock in samples if 11<clock<clocks[0]])==4
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish(f'jam-{n}-{level}',tb,before)


@cocotb.test()
@cocotb.parametrize(n=[4,9,16])
async def test_se0_queue_and_final_idle_bit(dut,n):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);await tb.start(config())
    token=ctrl('LINE',(n-1)<<8|16)
    tb.send(token,at=10);await tb.until(180)
    assert tb.takes==[(10,*token)]
    assert all(not row['aoe'] for row in tb.log if 5<=row['n']<10)
    driven=[row for row in tb.log if row['n']>=5 and row['aoe']]
    assert len(driven)==(n+1)*8,(n,len(driven))
    clocks=[row['n'] for row in driven]
    assert clocks==list(range(clocks[0],clocks[0]+(n+1)*8))
    assert all(row['a']==0 and row['noe'] and row['nn']==0 for row in driven[:n*8])
    assert all(row['a']==1 and row['noe'] and row['nn']==0 for row in driven[n*8:])
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish(f'se0-{n}',tb,before)


@cocotb.test()
@cocotb.parametrize(bit=[511,1023,1535,2043],blocked=[0,1])
async def test_late_readback_status_and_blocked_overflow(dut,bit,blocked):
    """P26 status includes the late line-bit index; P-G41 retains the first."""
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);bus=PAD['uio0'];count=bit+4
    await tb.start(encode(txmode=enum('txmode','bitsync'),rxmode=enum('rxmode','bitsync'),
        pin_a=bus,idle=1,od=1,order=1,tx_lentok=1,rx_nbits=16,
        period=q8(8),sampleofs=q8(6),idle_bits=31),pads=0xffffff)
    bits=[index%2 for index in range(count)]
    data=[]
    for first in range(0,count,12):
        part=bits[first:first+12];value=0
        for value_bit in part:value=(value<<1)|value_bit
        data.append((DATA,(len(part)-1)<<12|value))
    tokens=[ctrl('FRAME',2048|count),ctrl('SYNC'),ctrl('LINE',3)]+data
    tb.send(*tokens,at=10)
    while not any(tag==EVENT and word==0x9001 for _,tag,word in tb.loads):
        assert tb.n<1000
        await tb.settle(8)
    start=next(clock for clock,tag,word in tb.loads if tag==EVENT and word==0x9001)
    # Stop drain before a preceding complete 16-bit word, so the producer is
    # already occupied when the readback status needs its one waiting slot.
    if blocked:tb.poke(start+8*(bit-20),sub_ready=0)
    tb.drive(start+1+8*bit,bus,0)
    tb.drive(start+1+8*(bit+1),bus,1)
    await tb.until(start+8*(bit+4))
    tail=[ctrl('JAM',2),ctrl('SYNC')]
    tb.send(*tail,at=tb.n+1)
    await tb.until_taken(len(tokens)+len(tail))
    await tb.settle(20)
    if blocked:tb.poke(tb.n+1,sub_ready=1)
    await tb.settle(30)
    expected=(EVENT,0xb000|(bit<<1))
    status=[(tag,word) for _,tag,word in tb.loads if tag==EVENT]
    assert status.count(expected)==1,(bit,blocked,status)
    assert status.count((EVENT,0xc001))==int(not blocked),(bit,blocked,status)
    assert not tb.log[-1]['late'] and tb.log[-1]['ovr']==blocked
    finish(f'readback-{bit}-{blocked}',tb,before)


@cocotb.test()
async def test_refusal_status_waits_and_reports_overflow(dut):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);await tb.start(config(),sub_ready=False)
    tokens=[ctrl('JAM',2),ctrl('SYNC'),ctrl('SYNC'),ctrl('SYNC')]
    tb.send(*tokens,at=10);await tb.until(35)
    assert tb.takes==[(10+i,*token) for i,token in enumerate(tokens)]
    assert [(tag,word) for _,tag,word in tb.loads]==[(EVENT,0xc001)]
    assert tb.log[-1]['ovr']==1 and not tb.log[-1]['late']
    tb.poke(36,sub_ready=1);await tb.until(50)
    assert [(tag,word) for _,tag,word in tb.loads]==[(EVENT,0xc001)]*2
    finish('refusal-overflow',tb,before)


