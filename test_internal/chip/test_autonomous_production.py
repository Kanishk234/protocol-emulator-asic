"""Actual chip pin-only stimulus; independent phase-shifted SPI master.
Local journal fsync validates reference host sequence, not board durability.
"""
import cocotb, json, os
from binascii import crc_hqx
from struct import pack
from collections import deque
from pathlib import Path
from cocotb.triggers import ClockCycles, Timer, FallingEdge
from chiplib import HM, Wire, load, start, CSN, SCK, MOSI, MISO
from protomodels import uart

def crc(body, context=b''):
    return pack('>H',crc_hqx(context+body,0xffff))
def decode(frame,epoch,start,ticket,capacity):
    ctx=pack('>HHHB',epoch,start,ticket,capacity)
    assert len(frame)==(capacity*10+7)//8+3
    assert frame[-2:]==crc(frame[:-2],ctx)
    assert frame[-3]&0xc0==0x80
    n=frame[-3]&63
    assert 0<n<=capacity
    pad=(len(frame)-3)*8-10*n
    v=int.from_bytes(frame[:-3],'big')
    assert not v&((1<<pad)-1)
    v>>=pad
    return [(v>>(10*i))&1023 for i in range(n-1,-1,-1)]
def ack(epoch,start,ticket,capacity,end,ack_ticket=None):
    body=pack('>HH',end,ticket if ack_ticket is None else ack_ticket)
    return body+crc(body,pack('>HHHB',epoch,start,ticket,capacity))
async def prepare(d,payload=bytes(range(15)),epoch=771):
    p=await start(d,ui=1)
    await load(p,'uart_rolling_capture',PERIOD=24,ARM_ID=epoch)
    q=deque(uart.encode(payload,24,idle_bits=0))
    w=Wire(p,lambda *_:({0:q.popleft() if q else 1},None),{})
    await ClockCycles(d.clk,len(q)+160);w.stop()
    await ClockCycles(d.clk,40,rising=False)
    assert await p.read(0x80a0,3)==[len(payload),0,epoch]
    return p
async def arm(p,epoch,n):
    await p.write(0x00f0,[epoch,n,0]);await p.write(0x00f3,[0x4c53])
    await ClockCycles(p.d.clk,40,rising=False)
async def irq(d,limit=5000):
    for _ in range(limit):
        if int(d.uo_out.value)&64:return
        await Timer(20,unit='ns')
    raise AssertionError('timeout READY or release IRQ')
async def xfer_open(p,bs):
    out=[]
    for v in bs:
        x=0
        for i in range(7,-1,-1):
            p.set_ui(MOSI,(v>>i)&1);await Timer(80,unit='ns')
            x=(x<<1)|((int(p.d.uo_out.value)>>MISO)&1)
            p.set_ui(SCK,1);await Timer(80,unit='ns')
            p.set_ui(SCK,0)
        out.append(x)
    return bytes(out)
async def select(p):
    await Timer(7,unit='ns');p.set_ui(CSN,0);await Timer(340,unit='ns')
async def deselect(p):
    await Timer(80,unit='ns');p.set_ui(CSN,1);await Timer(340,unit='ns')
async def pull(p,epoch,start,ticket,capacity,bad=False,ack_ticket=None):
    await irq(p.d);await select(p);await xfer_open(p,bytes([64|capacity]))
    frame=await xfer_open(p,bytes((capacity*10+7)//8+3))
    words=decode(frame,epoch,start,ticket,capacity)
    # Durable-reference publication must precede ACK; never derive from chip sideband.
    path=Path('journal.jsonl')
    with path.open('a') as f:
        f.write(json.dumps(dict(epoch=epoch,start=start,ticket=ticket,words=words))+'\n')
        f.flush();os.fsync(f.fileno())
    a=ack(epoch,start,ticket,capacity,start+len(words),ack_ticket)
    if bad:a=a[:-1]+bytes([a[-1]^1])
    await xfer_open(p,a)
    if bad:
        await deselect(p);return words
    await irq(p.d)
    # ensure first footer bit loaded after committed IRQ.
    await Timer(20,unit='ns')
    footer=await xfer_open(p,bytes(5));await deselect(p)
    assert footer[0]==0xa2 and footer[1:3]==pack('>H',start+len(words)) and footer[-2:]==crc(footer[:3],pack('>H',epoch)),footer.hex()
    return words
@cocotb.test()
async def production_pad_pull(d):
    data=bytes(range(39));p=await prepare(d,data)
    await arm(p,771,len(data))
    assert int(d.u_chip.auto_active.value)
    a=await pull(p,771,0,1,15);b=await pull(p,771,15,2,24)
    assert a+b==[0x200|(x<<1) for x in data]
    assert int(d.u_chip.g_auto.u_session.released.value)==39
    assert not int(d.u_chip.g_auto.u_session.bad.value)
    Path('production-pad-receipt.json').write_text(json.dumps(dict(count=len(a+b),ordered=True,released=39)))
@cocotb.test()
async def production_metadata_mismatch(d):
    p=await prepare(d);await arm(p,771,14)
    assert not int(d.u_chip.auto_active.value)
    assert await p.read(0x00f3)==[9]
    assert await p.read(HM['id'])
@cocotb.test()
async def production_bad_wire_ack_fenced(d):
    p=await prepare(d);await arm(p,771,15)
    await pull(p,771,0,1,15,bad=True)
    await ClockCycles(d.clk,300)
    assert int(d.u_chip.auto_active.value)
    assert int(d.u_chip.g_auto.u_session.released.value)==0
    assert int(d.u_chip.g_auto.u_session.bad.value)
    assert not int(d.u_chip.auto_hin_req.value)
@cocotb.test()
async def default_off_arm_register_inert(d):
    p=await prepare(d);await arm(p,771,15)
    assert await p.read(0x00f3)==[0]
    assert not int(d.u_chip.auto_active.value)
    assert await p.read(0x80a0,3)==[15,0,771]
@cocotb.test()
async def production_missing_footer_query_exact(d):
    p=await prepare(d);await arm(p,771,15)
    await irq(d);await select(p);await xfer_open(p,b'\x4f')
    frame=await xfer_open(p,bytes(22));words=decode(frame,771,0,1,15)
    assert words==[0x200|(x<<1) for x in range(15)]
    j=Path('pending-recovery.json')
    body=dict(epoch=771,start=0,ticket=1,end=15,words=words)
    with j.open('w') as f:
        json.dump(body,f);f.flush();os.fsync(f.fileno())
    await xfer_open(p,ack(771,0,1,15,15));await irq(d)
    # Abandon after real committed IRQ; worker reloads same immutable pending record.
    await deselect(p);await ClockCycles(d.clk,40,rising=False)
    assert int(d.u_chip.g_auto.u_session.released.value)==15
    restored=json.loads(j.read_text());assert restored==body
    await select(p);await xfer_open(p,b'\xc1')
    reply=await xfer_open(p,bytes(5));await deselect(p)
    expected=b'\xa2'+pack('>H',restored['end'])
    assert reply==expected+crc(expected,pack('>H',restored['epoch']))
    await ClockCycles(d.clk,40,rising=False)
    assert int(d.u_chip.g_auto.u_session.released.value)==15
    assert not int(d.u_chip.g_auto.u_session.bad.value)
    Path('production-recovery-receipt.json').write_text(json.dumps(dict(exact=True,confirmed=15,receipt=reply.hex(),second_ack=False)))
@cocotb.test()
async def production_overlong_arm_refused(d):
    p=await prepare(d);await p.write(0x00f0,[771,15,0])
    await p.write(0x00f3,[0x4c53,0x1234]);await ClockCycles(d.clk,40,rising=False)
    assert not int(d.u_chip.auto_active.value)
    assert await p.read(0x00f3)==[9]
@cocotb.test()
async def production_partial_arm_no_activation(d):
    p=await prepare(d);await p.write(0x00f0,[771,15,0])
    # Legacy write command, address, only the high data byte; no complete word.
    await p.xfer(bytes([0x80,0,0xf3,0x4c]))
    await ClockCycles(d.clk,40,rising=False)
    assert not int(d.u_chip.auto_active.value)
    assert await p.read(0x00f3)==[1]
@cocotb.test()
async def production_abort_no_ack(d):
    p=await prepare(d);await arm(p,771,15)
    await irq(d);await select(p);await xfer_open(p,b'\x4f');await xfer_open(p,bytes(3))
    await deselect(p);await ClockCycles(d.clk,50)
    assert int(d.u_chip.g_auto.u_session.bad.value)
    assert int(d.u_chip.g_auto.u_session.released.value)==0

@cocotb.test()
async def production_independent_initial_tickets(d):
    data=bytes(range(15));p=await prepare(d,data)
    await p.write(0x00f4,[4,9]);await arm(p,771,15)
    assert int(d.u_chip.auto_active.value)
    got=await pull(p,771,0,4,15,ack_ticket=9)
    assert got==[0x200|(x<<1) for x in data]
    assert int(d.u_chip.g_auto.u_session.released.value)==15

@cocotb.test()
async def production_invalid_initial_ticket_refused(d):
    p=await prepare(d)
    await p.write(0x00f4,[4,65535]);await arm(p,771,15)
    assert not int(d.u_chip.auto_active.value)
    assert await p.read(0x00f3)==[9]

@cocotb.test()
async def production_arm_trailing_partial_refused(d):
    p=await prepare(d);await p.write(0x00f0,[771,15,0])
    await p.xfer(bytes([0x80,0,0xf3,0x4c,0x53,0x00]))
    await ClockCycles(d.clk,40,rising=False)
    assert not int(d.u_chip.auto_active.value)
    assert await p.read(0x00f3)==[9]
