"""Native BITSYNC long readback, blocked status delivery and wide JAM/SE0."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA,EVENT,ERR,PAD,PinTb,ctrl,encode,enum,q8

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_bs_remaining.py','test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
    'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+n for n in
    ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
     'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]
PERIOD=8
SENSE=PAD['ui0'];OUT=PAD['uo0'];NEG=PAD['uo1']


def stamp():return {n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in INPUTS}


def configuration(**overrides):
    values=dict(txmode=enum('txmode','bitsync'),rxmode=enum('rxmode','bitsync'),
        pin_a=OUT,pin_s=SENSE,pin_n=NEG,idle=1,order=1,period=q8(PERIOD),
        sampleofs=q8(6),idle_bits=31,rx_nbits=1,nbits=15,oe_auto=1)
    values.update(overrides);return encode(**values)


def receipt(name,before,tb,**extra):
    assert stamp()==before,'BITSYNC remaining inputs changed'
    prefix=os.environ.get('TRIPWIRE_BS_REMAINING_RESULT')
    if prefix:Path(prefix+'-'+name+'.json').write_text(json.dumps(dict(source_sha256=before,
        simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,full=True,
        takes=tb.takes,publications=tb.loads,**extra),indent=2)+'\n')


async def readback(tb,bits,blocked=False):
    await tb.start(configuration(),pads=0xffffff)
    tb.send(ctrl('LINE',2),at=10)
    tb.send(*[(DATA,65535)]*(bits//16),at=300)
    tb.drive(300,SENSE,0);tb.drive(300+bits*PERIOD,SENSE,1)
    if blocked:
        tb.pokes[360]={'sub_ready':0};tb.pokes[700]={'sub_ready':1}
    await tb.until(300+bits*PERIOD+20)


@cocotb.test()
async def test_long_readback_status_counts(dut):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);bits=1040
    await readback(tb,bits)
    events=[(tag,value) for _,tag,value in tb.loads if tag!=DATA]
    assert events==[(EVENT,0xa000|(i<<1)) for i in range(bits)],events[:20]
    data=[value for _,tag,value in tb.loads if tag==DATA]
    assert data[:bits]==[0]*bits and len(data)>=bits
    assert len(tb.takes)==1+bits//16
    assert all(not r['late'] and not r['ovr'] for r in tb.log)
    receipt('long-status',before,tb,bit_count=bits,
        scope='Finite native mode2 readback of1040 transmitted ones against externally sensed zero. Every line-bit status and received zero word checked; split sense pad, no stuffing/CRC/protocol claim.')


@cocotb.test()
async def test_blocked_status_preserves_first_and_drops_later(dut):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);await readback(tb,64,blocked=True)
    events=[(n,value) for n,tag,value in tb.loads if tag==EVENT]
    expected=list(range(8))+list(range(50,64))
    assert [value for _,value in events]==[0xa000|(i<<1) for i in expected],events
    assert next((n,value) for n,value in events if n>=700)==(701,0xa00e)
    assert not any(365<=n<=700 for n,_,_ in tb.loads),tb.loads
    assert all(not r['late'] for r in tb.log) and tb.log[-1]['ovr']==1
    tb.poke(tb.n+1,clr_overrun=1);await tb.settle(4)
    assert tb.log[-1]['ovr']==0
    receipt('blocked-status',before,tb,blocked_clocks=[360,700],retained_status=0xa00e,
        scope='Finite P-G41 first queued status retained, subsequent statuses/frame words dropped while actual subscriber blocks producer; queued EVENT resumes before new words, sticky OVERRUN clears on request.')


@cocotb.test()
async def test_response_jam_sixteen_bits_after_four_samples(dut):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut)
    await tb.start(configuration(rx_nbits=16),pads=0xffffff)
    # Offer after the first in-frame sample308. The four following samples
    # are316,324,332,340; the next boundary342 starts the response.
    tb.send(ctrl('JAM',(15<<8)|(3<<6)|(1<<5)),at=310)
    tb.drive(300,SENSE,0);await tb.until(520)
    driven=[r['n'] for r in tb.log if r['aoe']]
    assert driven==list(range(343,471)),(driven[:4],driven[-4:])
    assert all(tb.line(OUT,n)==1 and tb.line(NEG,n)==0 for n in driven)
    assert tb.takes==[(310,*ctrl('JAM',0xfe0))]
    assert all(tag==DATA and value==0 for _,tag,value in tb.loads),tb.loads
    assert all(not r['late'] and not r['ovr'] for r in tb.log)
    receipt('response-jam',before,tb,drive_interval=[343,471],length_bits=16,delay_samples=4,
        scope='Native response JAM longest length and delay, level1, actual OE and complementary pad waveform; externally started no-stuff frame, no protocol extension.')


@cocotb.test()
async def test_armed_jam_sixteen_high_bits_after_stuff_error(dut):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut)
    await tb.start(configuration(rx_nbits=16,stuff_n=5),pads=0xffffff)
    tb.send(ctrl('JAM',(15<<8)|(1<<5)|16),at=290)
    tb.drive(300,SENSE,0);await tb.until(530)
    assert tb.loads==[(348,ERR,0x1005)],tb.loads
    driven=[r['n'] for r in tb.log if r['aoe']]
    assert driven==list(range(351,479)),(driven[:4],driven[-4:])
    assert all(tb.line(OUT,n)==1 and tb.line(NEG,n)==0 for n in driven)
    assert tb.takes==[(290,*ctrl('JAM',0xf30))]
    assert all(not r['late'] and not r['ovr'] for r in tb.log)
    receipt('armed-jam',before,tb,drive_interval=[351,479],length_bits=16,stuff_error_line_bit=5,
        scope='Native armed sixteen-bit level1 JAM starts at next bit boundary after actual six-zero stuffing error. Exact ERR token and complete pad/OE interval checked.')


@cocotb.test()
async def test_sixteen_se0_bits_then_one_j_bit(dut):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut)
    await tb.start(configuration(rx_nbits=16),pads=0xffffff)
    tb.send(ctrl('LINE',0xf10),at=20);await tb.until(190)
    driven=[r['n'] for r in tb.log if r['aoe']]
    assert len(driven)==17*PERIOD and driven==list(range(driven[0],driven[0]+17*PERIOD)),driven
    assert all(tb.line(OUT,n)==0 and tb.line(NEG,n)==0 for n in driven[:16*PERIOD])
    assert all(tb.line(OUT,n)==1 and tb.line(NEG,n)==0 for n in driven[16*PERIOD:])
    assert all(r['noe']==r['aoe'] for r in tb.log)
    assert tb.takes==[(20,*ctrl('LINE',0xf10))] and not tb.loads
    assert all(not r['late'] and not r['ovr'] for r in tb.log)
    receipt('wide-se0',before,tb,drive_interval=[driven[0],driven[-1]+1],se0_bits=16,j_bits=1,
        scope='Native LINE longest sixteen-bit SE0 then J; exact both-low/complementary pad levels and OE duration. No USB protocol or analog claim.')
