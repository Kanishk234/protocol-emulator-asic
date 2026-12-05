"""Separate 8E1 firmware through chip ports with independent decoder checks."""
import hashlib
import json
import os
from pathlib import Path
import re

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import S,start,load,Wire,write_vcd,sigrok
from host import HM
from uart_parity_reference import encode,decode,frame

ROOT=Path(__file__).resolve().parents[2]
RESULTS=[]
INPUTS=sorted(set([str(p.relative_to(ROOT)) for folder in ['src','tools','macro']
    for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.v','.vh']]+
    ['spec/tripwire.yaml','programs/uart_even_parity.trw','test_internal/chip/chiplib.py',
     'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
     'test_internal/chip/uart_parity_reference.py','test_internal/chip/test_uart_parity.py']))
if os.environ.get('GATES')=='yes':INPUTS.append('test_internal/chip/tb_chip_gl.v')
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
@cocotb.parametrize(direction=['tx','rx'],baud=[9600,115200,460800,1000000])
async def test_native_uart_even_parity(dut,direction,baud):
    data=bytes([0,0xFF,0xA5,0x5A,0x80,1,0x7F,0xC3]);period=50_000_000/baud
    bad_parity={2,5};bad_stop={3}
    levels=iter(encode(data,period,bad_parity,bad_stop) if direction=='rx' else [])
    p=await start(dut,ui=1)
    await load(p,'uart_even_parity',BAUD=baud)
    wire=Wire(p,lambda *args:({0:next(levels,1)},None),
              {'tx':lambda uo,bus:uo&1,'rx':lambda uo,bus:p.ui&1})
    if direction=='tx':
        for byte in data:await p.push(byte)
        await ClockCycles(dut.clk,round(55*period))
        expected=[(byte,True,True) for byte in data]
    else:
        got=[]
        for _ in range(2000):
            token=await p.pop()
            if token is not None:got.append(token)
            if len(got)==len(data):break
        expected_tokens=[(S.TAGS['ERR'],frame(byte,i in bad_parity,i in bad_stop))
            if i in bad_parity|bad_stop else (S.TAGS['DATA'],byte)
            for i,byte in enumerate(data)]
        assert got==expected_tokens,(baud,got,expected_tokens)
        await ClockCycles(dut.clk,round(2*period))
        expected=[(byte,i not in bad_stop,i not in bad_parity) for i,byte in enumerate(data)]
    wire.stop()
    assert decode(wire.rec[direction],period)==expected
    assert await p.read(HM['unit_flags'],2)==[0,0],'Native pin OVERRUN/LATE'
    path=Path(os.environ['TRIPWIRE_UART_PARITY_RESULT']).with_name(f'uart_8e1_{direction}_{baud}.vcd')
    write_vcd(path,wire.rec)
    text=sigrok(path,f'uart:rx={direction}:baudrate={baud}:parity=even:format=hex','uart=rx-data')
    assert text is not None,'Independent 8E1 decoder required'
    decoded=[int(v,16) for v in re.findall(r'uart-\d+: ([0-9A-Fa-f]{2})\b',text)]
    assert decoded==list(data),(baud,direction,decoded)
    RESULTS.append(dict(direction=direction,baud=baud,frames=8,
        parity_errors=2 if direction=='rx' else 0,framing_errors=1 if direction=='rx' else 0,
        sigrok_sha256=hashlib.sha256(text.encode()).hexdigest(),
        vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))


@cocotb.test(stage=99)
async def test_accept_uart_parity_matrix(dut):
    assert len(RESULTS)==8 and {(r['direction'],r['baud']) for r in RESULTS}=={
        (d,b) for d in ['tx','rx'] for b in [9600,115200,460800,1000000]}
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}
    result=dict(scope='Separate two-lane 8E1 firmware on unchanged core: TX and RX '
        'tested separately at four baud settings, eight frames per case, even parity, '
        'bad-parity/bad-stop reporting and independent decoding. Finite RX bursts at '
        '1 Mbaud do not establish sustainable host-drained throughput or L5b proof.',
        source_sha256=HASHES,cases=RESULTS,gate_level=os.environ.get('GATES')=='yes',
        phase4_gate_complete=False)
    if result['gate_level']:
        result['netlist_sha256']=hashlib.sha256(Path(os.environ['NETLIST']).read_bytes()).hexdigest()
    Path(os.environ['TRIPWIRE_UART_PARITY_RESULT']).write_text(json.dumps(result,indent=2)+'\n')
