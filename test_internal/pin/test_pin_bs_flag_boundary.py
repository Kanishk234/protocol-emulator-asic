"""P27 flag delimiter boundary regression; default RTL currently fails at N=15."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import PinTb,PAD,DATA,EVENT,ctrl,encode,enum,q8

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_bs_flag_boundary.py','test_internal/pin/pinlib.py',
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
@cocotb.parametrize(stuff=[7,14,15],order=[0,1])
async def test_wide_flag_holdback_preserves_payload(dut,stuff,order):
    """P27's variable-width flag window must preserve all payload words."""
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);pin=PAD['ui0']
    await tb.start(encode(txmode=enum('txmode','bitsync'),rxmode=enum('rxmode','bitsync'),
        pin_a=pin,idle=1,order=order,rx_nbits=16,stuff_n=stuff,
        delim=enum('delim','flag'),period=q8(8),sampleofs=q8(6),idle_bits=31),pads=0xffffff)
    flag=[0]+[1]*(stuff+1)+[0]
    payload=[(0xa55a>>bit)&1 for bit in range(15,-1,-1)]*3
    stream=flag+payload+flag
    for index,value in enumerate(stream):tb.drive(300+index*8,pin,value)
    tb.drive(300+len(stream)*8,pin,1)
    await tb.until(300+(len(stream)+35)*8)
    word=0xa55a if order else 0x5aa5
    assert [(tag,data) for _,tag,data in tb.loads]==[(DATA,word)]*3+[(EVENT,0)]
    assert not tb.takes and all(not row['late'] and not row['ovr'] for row in tb.log)
    finish(f'holdback-{stuff}-{order}',tb,before)
