import json,platform
import cocotb
from cocotb.utils import get_sim_time
from pinlib import PinTb,PAD,DATA,enum,q8,encode
from protomodels import uart
import oracle as O

@cocotb.test()
@cocotb.parametrize(case=list(O.CASES))
async def receive(dut,case):
    tb=PinTb(dut)
    await tb.start(encode(rxmode=enum("rxmode","shift_rx"),idle=1,pin_a=PAD["ui0"],
        period=q8(50),sampleofs=q8(25),rx_nbits=10,autorearm=1))
    peer=uart.encode(O.PAYLOAD,50,idle_bits=4)
    assert DATA==0 and PAD["ui0"]==0 and len(peer)==O.N
    for n in range(1,len(peer)):
        if peer[n]!=peer[n-1]:tb.drive(n,0,peer[n])
    release,clears,*_=O.CASES[case]
    if release>1178:
        tb.pokes[1178]={"sub_ready":0}
        tb.pokes[release]={"sub_ready":1}
    for c in clears:tb.poke(c,clr_overrun=1)
    start=int(get_sim_time(unit="ps"))
    rows=[]
    for n in range(O.N):
        await tb.until(n)
        assert tb.n==n and int(get_sim_time(unit="ps"))==start+20000*n
        rows.append([int(getattr(dut,k).value) for k in O.FIELDS])
    with open(f"case_{case}.json","x") as out:
        json.dump(dict(name=case,start_ps=start,fields=O.FIELDS,rows=rows,python=platform.python_version(),
                     simulator=cocotb.SIM_NAME,version=cocotb.SIM_VERSION,cocotb=cocotb.__version__),out,separators=(",",":"))
