"""Checked full-width native RX words; exact DATA payload and publication clock."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA, PAD, PinTb, encode, enum

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_rx_words.py','test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
    'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+n for n in [
    'trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
    'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]
WORDS=[0xffff,0,0xaaaa,0x5555,0x9601,0x69fe,0xffff,0]


def stamp():return {n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in INPUTS}


@cocotb.test()
@cocotb.parametrize(order=[0,1])
async def test_linked_rx_16bit_words(dut,order):
    before=stamp();tb=PinTb(dut)
    data_pad,clock_pad=PAD['ui0'],PAD['ui1']
    await tb.start(encode(rxmode=enum('rxmode','linked_rx'),rx_edge=enum('rx_edge','rise'),
        order=order,pin_a=data_pad,pin_b=clock_pad,rx_nbits=16),pads=0xffffff^(1<<clock_pad))
    expected=[];first=20;half=4
    for word_index,word in enumerate(WORDS):
        bits=range(15,-1,-1) if order else range(16)
        for bit_index,bit in enumerate(bits):
            clock=first+(16*word_index+bit_index)*2*half
            tb.drive(clock,data_pad,(word>>bit)&1)
            tb.drive(clock+half,clock_pad,1)
            tb.drive(clock+2*half,clock_pad,0)
        expected.append((first+(16*word_index+15)*2*half+half+2,DATA,word))
    await tb.until(expected[-1][0]+8)
    assert tb.loads==expected,(tb.loads,expected)
    assert not tb.takes
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    assert stamp()==before,'RX word sources changed during simulation'
    result=dict(full=bool(int(os.environ['FULL'])),order=order,words=len(WORDS),bits=len(WORDS)*16,
        payloads=WORDS,publications=tb.loads,source_sha256=before,
        simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Native 16-bit linked RX, both bit orders, exact DATA values/publication clocks. Drained subscriber, finite component traffic only; no chip or physical timing claim.')
    prefix=os.environ.get('TRIPWIRE_RX_WORD_RESULT')
    if prefix:Path(prefix+f'-order{order}.json').write_text(json.dumps(result,indent=2)+'\n')
