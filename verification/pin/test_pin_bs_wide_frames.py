"""Long native BITSYNC frames: wide words, SETN overrides and FRAME counters."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA,EVENT,PAD,PinTb,ctrl,encode,enum,q8

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_bs_wide_frames.py','test_internal/pin/pinlib.py','test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt','spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]
CASES=[(2047,0),(1365,5),(682,10),(31,31)]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


def expected(length,encoded,order):
    bits=[((word>>(15-i))&1) for word in [0xa55a,0x5aa5,0,0xffff]*((length+63)//64) for i in range(16)][:length]
    bits[0]=0
    width=encoded if 1<=encoded<=16 else 16
    result=[]
    for start in range(0,length,width):
        part=bits[start:start+width]
        value=sum(bit<<(len(part)-1-index if order else index) for index,bit in enumerate(part))
        last=start+len(part)==length
        result.append((300+2+6+(start+len(part)-1)*8,EVENT if last else DATA,value&4095 if last else value))
    return bits,result


@cocotb.test()
@cocotb.parametrize(case=CASES,order=[0,1])
async def test_long_frame_setn_words_verdict(dut,case,order):
    assert int(os.environ['FULL'])==1
    before=stamp();length,encoded=case;bits,want=expected(length,encoded,order)
    tb=PinTb(dut);pin=PAD['ui0']
    await tb.start(encode(txmode=enum('txmode','bitsync'),rxmode=enum('rxmode','bitsync'),pin_a=pin,
        idle=1,order=order,period=q8(8),sampleofs=q8(6),idle_bits=31,rx_nbits=16,nbits=15),pads=0xffffff)
    tb.send(ctrl('SETN',32|encoded),ctrl('FRAME',2048|length),at=10)
    for index,bit in enumerate(bits):tb.drive(300+index*8,pin,bit)
    tb.drive(300+length*8,pin,1)
    await tb.until(300+(length+34)*8)
    assert tb.loads==want,(tb.loads[:3],want[:3],len(tb.loads),len(want))
    assert tb.takes==[(10,*ctrl('SETN',32|encoded)),(11,*ctrl('FRAME',2048|length))]
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_BS_WIDE_RESULT')
    if prefix:Path(prefix+f'-n{length}-setn{encoded}-order{order}.json').write_text(json.dumps(dict(length=length,encoded=encoded,order=order,bits=bits,publications=tb.loads,takes=tb.takes,
        source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Finite full-unit NRZ/no-CRC/no-stuffing external frames; exact word/verdict payloads and clocks through wide FRAME/SETN counts. No expanded CAN or new protocol claim.'),indent=2)+'\n')
