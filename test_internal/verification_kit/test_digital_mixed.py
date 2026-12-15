"""Opt-in UART + mode-0 SPI shared HOST_OUT RX pressure through chip pads."""
import json
from pathlib import Path
import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, ReadOnly
from chiplib import HM, TAGS, load_sequence, start, tripc

PROGRAM = """
program digital_mixed
pin U1: pin_a=ui7 rxmode=shift_rx nbits=10 period=24 idle=1
pin U2: pin_a=ui0 pin_b=ui1 pin_c=ui2 c_active=0 order=msb rxmode=linked_rx rx_edge=rise rx_nbits=8
connect L0.I0 <- U1.rx
connect L0.I1 <- U2.rx
connect HOST_OUT <- L0.O1
lane L0:
    K0 = 0x201
    K1 = 0x200
    states RX CHK
    slot: when RX, I0 is DATA do CMPM none <- I0, mask K0 val K1 -> f0 then CHK
    slot: when CHK, f0 == 1 do EXT O1 <- I0, f=0x71, deq then RX
    slot: when CHK, f0 == 0 do MOV O1 <- I0, tag ERR, deq then RX
    slot: when RX, I1 is DATA do MOV O1 <- I1, tag EVENT, deq
"""
MATRIX = (
    ("overlap-control", [0x31], 0x96),
    ("held-output", [0x61, 0x72, 0x83, 0x94, 0xA5, 0xB6], 0x69),
    ("recovery", [0xC7], 0x5A),
)

def pattern(us,ss):
    values = {}
    def put(t,b,v): values.setdefault(t,{})[b]=v
    for i,byte in enumerate(us):
        for k,v in enumerate([0]+[(byte>>bit)&1 for bit in range(8)]+[1]):
            put(32+i*240+k*24,7,v)
    put(80,2,0)
    for i in range(8):
        t=88+i*40
        put(t,0,(ss>>(7-i))&1)
        put(t+20,1,1)
        put(t+40,1,0)
    put(416,2,1)
    return values

def decode(rows):
    frames=[]; times=[]; i=1
    while i < len(rows)-230:
        if (rows[i-1]>>7)==1 and (rows[i]>>7)==0:
            samples=[(rows[i+12+k*24]>>7)&1 for k in range(10)]
            assert samples[0]==0 and samples[9]==1
            frames.append(sum(v<<k for k,v in enumerate(samples[1:9])))
            times.append((i,i+240))
            i+=240
        else:i+=1
    bits=[]; ss=[]; ranges=[]; begin=None
    for t in range(1,len(rows)):
        old=rows[t-1]; now=rows[t]
        if old&4 and not now&4:begin=t
        if not now&4 and not old&2 and now&2:bits.append(now&1)
        if not old&4 and now&4:
            assert begin is not None and len(bits)==8
            ranges.append((begin,t))
            ss.append(sum(v<<(7-i) for i,v in enumerate(bits)))
            bits=[];begin=None
    assert begin is None and len(ranges)==1
    overlap=max(0,min(times[0][1],ranges[0][1])-max(times[0][0],ranges[0][0]))
    return frames,ss,overlap

async def drive(dut,p,us,ss):
    schedule=pattern(us,ss); rows=[]
    for n in range(max(472,32+240*len(us)+40)):
        await FallingEdge(dut.clk)
        for b,v in schedule.get(n,{}).items():p.set_ui(b,v)
        await RisingEdge(dut.clk);await ReadOnly()
        rows.append(int(dut.ui_in.value))
    return rows

def grade(got,want):
    assert got==want,(got,want)

@cocotb.test()
async def simultaneous_uart_spi_rx_held_host_out(dut):
    p=await start(dut,ui=(1<<7)|(1<<2))
    image,_=tripc.compile_text(PROGRAM)
    for addr,words in load_sequence(image):await p.write(addr,words)
    records=[]
    for name,us,spi in MATRIX:
        rows=await drive(dut,p,us,spi)
        uart,spi_bytes,overlap=decode(rows)
        assert uart==us and spi_bytes==[spi] and overlap==192
        assert (await p.read(HM['host_status']))[0] & 0x8000
        flags=await p.read(HM['unit_flags']+1,2)
        pressure=name=="held-output"
        assert flags==[int(pressure),0],(name,flags)
        dut._log.info("MIXED_PRE_DRAIN %s",json.dumps(dict(id=name,flags=flags,overlap=overlap)))
        got=[]
        for _ in range(6):
            tok=await p.pop()
            if tok is not None:got.append(tok)
        retained=us[:2] if pressure else us
        # F3 + slot priority: first UART already occupies HOST_OUT, then
        # second UART (if present) has priority over the stored SPI byte.
        want=[(TAGS["DATA"],x) for x in retained]+[(TAGS["EVENT"],spi)]
        grade(got,want)
        assert (await p.read(HM['host_status']))[0] & 0x8000==0
        negatives=(list(reversed(got)),got+[(TAGS["DATA"],0x83)],
                   [(got[0][0],got[0][1]^1)]+got[1:])
        for bad in negatives:
            try:grade(bad,want)
            except AssertionError:pass
            else:raise AssertionError("corrupted scoreboard observation passed")
        if pressure:
            await p.write(HM['unit_flags']+1,[1])
            assert await p.read(HM['unit_flags']+1,2)==[0,0]
        rows_name=f"{name}.json"
        Path(rows_name).write_text(json.dumps(rows,separators=(',',':'))+'\n')
        records.append(dict(id=name,pad_trace=rows_name,uart_input=uart,spi_input=spi_bytes,
           overlap_clocks=overlap,host_tokens=got,uart_not_delivered=us[2:] if pressure else [],
           uart_overrun=flags[0],negative_controls=3))
    Path("mixed-ledger.json").write_text(json.dumps(records,indent=2)+'\n')
