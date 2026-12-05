"""Wire-level witness and service-premise check for the UART no-overrun proof."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge,ReadOnly
from chiplib import Wire,start,load,write_vcd,sigrok,hex_bytes,S
from protomodels import uart
from host import HM

ROOT=Path(__file__).resolve().parents[2]


@cocotb.test()
async def test_default_uart_all_bytes_back_to_back(dut):
    inputs=sorted(set([str(p.relative_to(ROOT)) for folder in ['src','tools','macro']
        for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.v','.vh']]+
        ['spec/tripwire.yaml','programs/uart.trw','test_internal/chip/chiplib.py',
         'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
         'test_internal/chip/test_uart_acceptance.py']))
    before={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    p=await start(dut,ui=1)
    image=await load(p,'uart')
    assert image['params']['BAUD']==115200
    period=50_000_000/115200
    message=bytes(range(256));broken={0,31,128,255}
    wave=uart.encode(message,period,bad_stop=broken)
    levels=iter(wave)
    wire=Wire(p,lambda *args:({0:next(levels,1)},None),
              {'rx':lambda uo,bus:p.ui&1})
    arrivals=[];clock=0
    rx_index=S.FABRIC_PRODUCERS.index('U1.rx')
    reply_index=S.FABRIC_PRODUCERS.index('L0.O1')

    async def premise_watch():
        nonlocal clock
        c=dut.u_chip
        while True:
            await FallingEdge(dut.clk)
            await ReadOnly()
            if int(c.p_load.value)>>rx_index&1:
                assert not (int(c.p_valid.value)>>reply_index&1) or int(c.all_taken.value)>>reply_index&1, \
                    'Host drain premise violated at next RX completion'
                arrivals.append(clock)
            clock+=1
    task=cocotb.start_soon(premise_watch())
    got=[]
    for _ in range(4096):
        token=await p.pop()
        if token is not None:got.append(token)
        if len(got)==len(message) and wire.clocks>=len(wave):break
    wire.stop();task.cancel()
    assert len(got)==256 and len(arrivals)==256,(len(got),len(arrivals))
    expected=[(S.TAGS['ERR'],b<<1) if i in broken else (S.TAGS['DATA'],b)
              for i,b in enumerate(message)]
    assert got==expected
    assert min(b-a for a,b in zip(arrivals,arrivals[1:]))>=9
    assert await p.read(HM['unit_flags']+1,1)==[0],'Native U1 OVERRUN/LATE'
    assert uart.decode(wire.rec['rx'],period)==[(b,i not in broken) for i,b in enumerate(message)]
    path=Path(os.environ['TRIPWIRE_UART_ACCEPTANCE_RESULT']).with_suffix('.vcd')
    write_vcd(path,wire.rec)
    decoded=sigrok(path,'uart:rx=rx:baudrate=115200:format=hex','uart=rx-data')
    assert decoded is not None,'Independent sigrok decode required'
    assert hex_bytes(decoded,r'uart-\d+: ')==list(message)
    assert before=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    receipt=dict(scope='Finite full-chip digital witness for the default 115200-baud '
        'receive-only UART composition: all 256 payload values, contiguous 8N1 '
        'frames, four bad stop bits, native RX completion/host-drain premise checked '
        'at every arrival. Proof of arbitrary-length no-overrun is separate formal evidence.',
        source_sha256=before,pin_registers=image['pin_regs']['U1'],frames=256,
        framing_errors=len(broken),host_drain_checks=len(arrivals),
        minimum_completion_spacing=min(b-a for a,b in zip(arrivals,arrivals[1:])),
        native_status=0,sigrok_bytes=256,sigrok_sha256=hashlib.sha256(decoded.encode()).hexdigest(),vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        phase4_gate_complete=False)
    Path(os.environ['TRIPWIRE_UART_ACCEPTANCE_RESULT']).write_text(json.dumps(receipt,indent=2)+'\n')
