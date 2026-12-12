"""Native P4/P-G11 checks for odd-fraction TX residue and coincident samples."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA,PAD,PinTb,ctrl,encode,enum

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_remaining_paths.py','test_internal/pin/pinlib.py',
        'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
        'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+n for n in
        ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
         'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():return {n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in INPUTS}


def receipt(name,before,**observations):
    assert stamp()==before,'Native TX/RX test inputs changed'
    prefix=os.environ.get('TRIPWIRE_PIN_REMAINING_RESULT')
    if prefix:
        Path(prefix+'-'+name+'.json').write_text(json.dumps(dict(source_sha256=before,
            full=bool(int(os.environ['FULL'])),simulator=cocotb.SIM_NAME,
            simulator_version=cocotb.SIM_VERSION,**observations),indent=2)+'\n')


@cocotb.test()
@cocotb.parametrize(order=[0,1])
async def test_odd_fraction_shift_words(dut,order):
    """P4: every edge and take across odd-length, odd-fraction native bursts."""
    before=stamp();tb=PinTb(dut);pad=PAD['uo0'];period=5*256+1
    words=[65535,65535,0,0x2d3b,0]*5;length=15
    await tb.start(encode(txmode=enum('txmode','shift'),idle=0,pin_a=pad,
                          period=period,nbits=length-1,order=order))
    tb.send(*[(DATA,w) for w in words],at=10)
    start=11*256
    until=(start+len(words)*length*period)//256+20
    await tb.until(until)
    actions=[]
    for index,word in enumerate(words):
        bits=range(length-1,-1,-1) if order else range(length)
        for bit_index,bit in enumerate(bits):
            edge=(start+(index*length+bit_index)*period)//256
            actions.append((edge,(word>>bit)&1))
    actions.append(((start+len(words)*length*period)//256,0))
    expected_takes=[(start+i*length*period)//256-1 for i in range(len(words))]
    assert [t for t,tag,value in tb.takes]==expected_takes,(tb.takes,expected_takes)
    assert [(tag,value) for t,tag,value in tb.takes]==[(DATA,w) for w in words]
    expected=0;index=0
    for clock in range(5,until+1):
        while index<len(actions) and actions[index][0]<clock:
            expected=actions[index][1];index+=1
        assert tb.line(pad,clock)==expected,(clock,tb.line(pad,clock),expected)
    assert not tb.loads and all(not r['late'] and not r['ovr'] for r in tb.log)
    receipt('shift'+str(order),before,period_q8=period,word_bits=length,order=order,
        words=words,takes=tb.takes,checked_clocks=until-4,
        scope='Finite exact native pad/take waveform, odd fractional residue across twenty-five15-bit bursts including a full low-fraction carry. No chip or physical timing claim.')


@cocotb.test()
async def test_linked_and_manual_sample_collision(dut):
    """P-G11: mode sample wins, extra SAMPLE is lost and OVERRUN is sticky."""
    before=stamp();tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1']
    await tb.start(encode(pin_a=a,pin_b=b,rxmode=enum('rxmode','linked_rx'),
                          rx_edge=enum('rx_edge','rise'),rx_nbits=1),pads=0xffffff^(1<<b))
    # SYNC at10 anchors cursor11; SAMPLE +11 and synchronized rise both land22.
    tb.send(ctrl('SYNC'),ctrl('SAMPLE',11),at=10)
    tb.drive(20,b,1);tb.drive(28,b,0)
    await tb.until(35)
    assert [t for t,tag,value in tb.takes]==[10,11]
    assert tb.loads==[(22,DATA,1)],tb.loads
    assert tb.log[22]['ovr']==0 and all(tb.log[n]['ovr']==1 for n in range(23,36))
    assert all(not r['late'] for r in tb.log)
    tb.poke(40,clr_overrun=1);await tb.until(45)
    assert tb.log[41]['ovr']==0 and tb.log[45]['ovr']==0
    assert tb.loads==[(22,DATA,1)]
    receipt('collision',before,takes=tb.takes,publications=tb.loads,
        sample_clock=22,sticky_overrun_clocks=[23,35],clear_observed_clock=41,
        scope='Finite native coincident mode/manual sample: exactly one DATA publication, extra sample lost, sticky OVERRUN and explicit clear. No chip or physical timing claim.')
