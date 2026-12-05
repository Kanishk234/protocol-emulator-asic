"""Endpoint RX-rate witnesses for existing 8N1 firmware; finite bursts only."""
import hashlib
import json
import os
from pathlib import Path
import re

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import S,start,load,Wire,write_vcd,sigrok
from host import HM
from protomodels import uart

ROOT=Path(__file__).resolve().parents[2]
RESULTS=[]
INPUTS=sorted(set([str(p.relative_to(ROOT)) for folder in ['src','tools','macro']
    for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.v','.vh']]+
    ['spec/tripwire.yaml','programs/uart.trw','test_internal/chip/chiplib.py',
     'test_internal/chip/tb_chip.v','test_internal/chip/Makefile','test_internal/chip/test_uart_rates.py']))
if os.environ.get('GATES')=='yes':INPUTS.append('test_internal/chip/tb_chip_gl.v')
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
@cocotb.parametrize(baud=[9600,1000000])
async def test_legacy_uart_rx_endpoints(dut,baud):
    data=bytes([0xA5,0,0xFF,0x5A]);bad={2};period=50_000_000/baud
    p=await start(dut,ui=1);await load(p,'uart',BAUD=baud)
    levels=iter(uart.encode(data,period,bad_stop=bad))
    wire=Wire(p,lambda *args:({0:next(levels,1)},None),{'rx':lambda uo,bus:p.ui&1})
    got=[]
    for _ in range(1500):
        token=await p.pop()
        if token is not None:got.append(token)
        if len(got)==len(data):break
    assert got==[(S.TAGS['ERR'],byte<<1) if i in bad else (S.TAGS['DATA'],byte)
                 for i,byte in enumerate(data)],(baud,got)
    await ClockCycles(dut.clk,round(2*period));wire.stop()
    assert await p.read(HM['unit_flags']+1,1)==[0]
    assert uart.decode(wire.rec['rx'],period)==[(byte,i not in bad) for i,byte in enumerate(data)]
    path=Path(os.environ['TRIPWIRE_UART_RATES_RESULT']).with_name(f'uart_8n1_rx_{baud}.vcd')
    write_vcd(path,wire.rec)
    text=sigrok(path,f'uart:rx=rx:baudrate={baud}:format=hex','uart=rx-data')
    assert text is not None
    assert [int(v,16) for v in re.findall(r'uart-\d+: ([0-9A-Fa-f]{2})\b',text)]==list(data)
    RESULTS.append(dict(baud=baud,frames=4,framing_errors=1,native_status=0,
        sigrok_sha256=hashlib.sha256(text.encode()).hexdigest(),
        vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))


@cocotb.test(stage=99)
async def test_accept_uart_endpoint_matrix(dut):
    assert len(RESULTS)==2 and {r['baud'] for r in RESULTS}=={9600,1000000}
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}
    result=dict(scope='Existing 8N1 firmware RX at9600 and1Mbaud: four-frame bursts, '
        'bad-stop reporting and recovery, no native overrun, independent decoder. '
        'No sustainable1Mbaud host-drained throughput claim.',source_sha256=HASHES,
        cases=RESULTS,gate_level=os.environ.get('GATES')=='yes',phase4_gate_complete=False)
    if result['gate_level']:
        result['netlist_sha256']=hashlib.sha256(Path(os.environ['NETLIST']).read_bytes()).hexdigest()
    Path(os.environ['TRIPWIRE_UART_RATES_RESULT']).write_text(json.dumps(result,indent=2)+'\n')
