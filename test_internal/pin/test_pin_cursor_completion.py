"""Complete fractional words, scheduled commands and the P32 cursor horizon."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA,PAD,PinTb,ctrl,encode,enum,q8

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_cursor_completion.py','test_internal/pin/pinlib.py',
        'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
        'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in [
        'trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
        'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


def finish(case,tb,before):
    assert stamp()==before,'Completion-test inputs changed during simulation'
    prefix=os.environ.get('TRIPWIRE_CURSOR_COMPLETION_RESULT')
    if prefix:
        Path(prefix+'-'+case+'.json').write_text(json.dumps(dict(case=case,
            full=bool(int(os.environ['FULL'])),source_sha256=before,takes=tb.takes,
            publications=tb.loads,last_clock=tb.n,simulator=cocotb.SIM_NAME,
            simulator_version=cocotb.SIM_VERSION),indent=2)+'\n')


def check_wave(tb,pad,actions,last):
    value=0
    for clock in range(5,last+1):
        value=actions.get(clock-1,value)
        assert tb.line(pad,clock)==value,(clock,tb.line(pad,clock),value)


@cocotb.test()
@cocotb.parametrize(order=[0,1],period=[1025,1537])
async def test_completed_odd_fraction_words(dut,order,period):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0'];width=15
    await tb.start(encode(txmode=enum('txmode','shift'),order=order,idle=0,
                          pin_a=pad,period=period,nbits=width-1))
    words=[0xffff,0,0xaaaa,0x5555]*8
    tb.send(*[(DATA,word) for word in words],at=10)
    start=11*256;actions={};takes=[10]
    for index,word in enumerate(words):
        bits=range(width-1,-1,-1) if order else range(width)
        for bit_index,bit in enumerate(bits):
            actions[(start+bit_index*period)>>8]=(word>>bit)&1
        start+=width*period
        if index+1<len(words):takes.append((start>>8)-1)
    actions[start>>8]=0
    await tb.until((start>>8)+8)
    assert [row[0] for row in tb.takes]==takes
    check_wave(tb,pad,actions,tb.n)
    assert not tb.loads
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish(f'fraction-{order}-{period}',tb,before)


@cocotb.test()
async def test_word_waits_for_future_cursor(dut):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','shift'),idle=0,pin_a=pad,
                          period=q8(4),nbits=15))
    tb.send(ctrl('SYNC'),ctrl('GAP',12),(DATA,0xffff),at=10)
    await tb.until(100)
    assert tb.takes==[(10,*ctrl('SYNC')),(11,*ctrl('GAP',12)),(12,DATA,0xffff)]
    check_wave(tb,pad,{23:1,87:0},100)
    assert not tb.loads
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish('future-word',tb,before)


@cocotb.test()
async def test_future_rx_setn_preserves_wide_argument(dut):
    before=stamp();tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1']
    await tb.start(encode(txmode=enum('txmode','level'),pin_a=PAD['uo0'],pin_s=a,
        pin_b=b,rxmode=enum('rxmode','linked_rx'),rx_nbits=2),pads=0xffffff&~(1<<b))
    # P18: an out-of-range RX length clamps to 16 and persists across words
    # until another RX SETN. Both changes take effect at the future cursor.
    tb.send(ctrl('SYNC'),ctrl('GAP',12),ctrl('SETN',32|24),at=10)
    for bit in range(32):
        clock=30+8*bit
        tb.drive(clock,a,int(bit<16));tb.drive(clock,b,1);tb.drive(clock+4,b,0)
    tb.send(ctrl('SYNC'),ctrl('GAP',12),ctrl('SETN',32|1),at=320)
    for clock,value in [(350,1),(358,0)]:
        tb.drive(clock,a,value);tb.drive(clock,b,1);tb.drive(clock+4,b,0)
    await tb.until(380)
    assert tb.takes==[(10,*ctrl('SYNC')),(11,*ctrl('GAP',12)),(12,*ctrl('SETN',56)),
                     (320,*ctrl('SYNC')),(321,*ctrl('GAP',12)),(322,*ctrl('SETN',33))]
    assert tb.loads==[(152,DATA,0xffff),(280,DATA,0),(352,DATA,1),(360,DATA,0)]
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish('future-rx-setn',tb,before)


@cocotb.test()
@cocotb.parametrize(sample_edge=['rise','fall'])
async def test_simultaneous_sample_counts_once_and_overruns(dut,sample_edge):
    before=stamp();tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1'];inactive=int(sample_edge=='fall')
    pads=(0xffffff&~(1<<b))|(inactive<<b)
    await tb.start(encode(txmode=enum('txmode','level'),pin_a=PAD['uo0'],pin_s=a,
        pin_b=b,rxmode=enum('rxmode','linked_rx'),rx_edge=enum('rx_edge',sample_edge),
        rx_nbits=2),pads=pads)
    tb.send(ctrl('SAMPLE'),at=10)
    for clock in [9,17]:
        tb.drive(clock,b,1-inactive);tb.drive(clock+4,b,inactive)
    tb.poke(25,clr_overrun=1)
    await tb.until(40)
    assert tb.takes==[(10,*ctrl('SAMPLE'))]
    assert tb.loads==[(19,DATA,3)]
    assert tb.log[20]['ovr'] and not tb.log[26]['ovr']
    assert all(not row['late'] for row in tb.log)
    finish('sample-'+sample_edge,tb,before)


@cocotb.test()
async def test_alternating_three_and_four_bit_words(dut):
    before=stamp();tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1']
    cfg=dict(rxmode=enum('rxmode','linked_rx'),pin_a=a,pin_b=b,rx_nbits=3)
    await tb.start(encode(**cfg,rx_nbits2=4),pads=0xffffff&~(1<<b))
    for bit in range(7):
        clock=20+8*bit;tb.drive(clock,b,1);tb.drive(clock+4,b,0)
    await tb.until(80)
    assert tb.loads==[(38,DATA,7),(70,DATA,15)]
    await tb.write(encode(**cfg,rx_nbits2=0));await tb.settle(5)
    assert tb.loads==[(38,DATA,7),(70,DATA,15)]
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish('alternate-lengths',tb,before)


@cocotb.test()
async def test_cursor_horizon_blocks_then_accepts(dut):
    before=stamp();tb=PinTb(dut)
    await tb.start(encode(txmode=enum('txmode','level'),idle=0,pin_a=PAD['uo0']))
    tb.send(ctrl('SYNC'),*([ctrl('GAP',4095)]*9),at=10)
    await tb.until(4200)
    # SYNC at 10 gives cursor 11. P32 allows a new cursor at most 32768
    # ticks after n, hence GAP nine first fits at 11+9*4095-32768 = 4098.
    expected=[(10,*ctrl('SYNC'))]+[(11+i,*ctrl('GAP',4095)) for i in range(8)]
    expected.append((4098,*ctrl('GAP',4095)))
    assert tb.takes==expected,(tb.takes,expected)
    assert not tb.loads
    assert all(tb.line(PAD['uo0'],clock)==0 for clock in range(5,4201))
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    finish('horizon',tb,before)
