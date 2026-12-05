"""All four SPI controller modes and both word sizes on the frozen native chip."""
import hashlib
import json
import os
from pathlib import Path
import re

import cocotb
from cocotb.triggers import ClockCycles
from chiplib import S,start,load,Wire,write_vcd,sigrok
from spi_modes_reference import ModeTarget,recipe

ROOT=Path(__file__).resolve().parents[2]
RESULTS=[]
INPUTS=sorted(set([str(p.relative_to(ROOT)) for folder in ['src','tools','macro']
    for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.v','.vh']]+
    ['spec/tripwire.yaml','programs/spi_controller_modes.trw','test_internal/chip/chiplib.py',
     'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
     'test_internal/chip/spi_modes_reference.py','test_internal/chip/test_spi_modes.py']))
if os.environ.get('GATES')=='yes':INPUTS.append('test_internal/chip/tb_chip_gl.v')
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
@cocotb.parametrize(mode=[0,1,2,3],bits=[8,16],period=[20,50])
async def test_native_spi_modes(dut,mode,bits,period):
    mask=(1<<bits)-1;values=[0,mask,mask//3,0xA53C&mask];first=0x5AA5&mask
    p=await start(dut)
    await load(p,'spi_controller_modes',**recipe(mode,bits,period))
    peer=ModeTarget(mode,bits,first)
    wire=Wire(p,lambda uo,*args:({0:peer.step(uo&1,uo>>1&1,uo>>2&1)},None),
        {'sck':lambda uo,bus:uo&1,'mosi':lambda uo,bus:uo>>1&1,
         'cs':lambda uo,bus:uo>>2&1,'miso':lambda uo,bus:peer.miso})
    await p.push(0,S.TAGS['EVENT'])
    for value in values:await p.push(value,S.TAGS['DATA'])
    for _ in range(100):
        if len(p.outq)==len(values):break
        await p.poll()
    assert peer.received==values,(mode,bits,period,peer.received)
    assert p.outq==[(S.TAGS['DATA'],value) for value in [first]+values[:-1]],p.outq
    await p.push(1,S.TAGS['EVENT'])
    await ClockCycles(dut.clk,2*period+50)
    wire.stop()
    assert int(dut.uo_out.value)&1==mode>>1
    # Last CS rise must follow the final trailing clock edge.
    rec=wire.rec
    rises=[i for i in range(1,len(rec['cs'])) if rec['cs'][i] and not rec['cs'][i-1]]
    assert len(rises)==1 and rec['sck'][rises[0]]==mode>>1,rises
    path=Path(os.environ['TRIPWIRE_SPI_MODES_RESULT']).with_name(f'spi_mode{mode}_{bits}_{period}.vcd')
    write_vcd(path,rec)
    hashes={}
    for signal,expected in [('mosi',[*values]),('miso',[first]+values[:-1])]:
        text=sigrok(path,f'spi:clk=sck:mosi=mosi:miso=miso:cs=cs:cpol={mode>>1}:cpha={mode&1}:wordsize={bits}',f'spi={signal}-data')
        assert text is not None,'Independent SPI decoder required'
        got=[int(word,16) for word in re.findall(r'spi-\d+: ([0-9A-Fa-f]+)\b',text)]
        assert got==expected,(mode,bits,period,signal,got,expected)
        hashes[signal]=hashlib.sha256(text.encode()).hexdigest()
    RESULTS.append(dict(mode=mode,bits=bits,period=period,words=len(values),
        sigrok_sha256=hashes,vcd_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))


@cocotb.test(stage=99)
async def test_accept_spi_matrix(dut):
    assert len(RESULTS)==16
    assert {(r['mode'],r['bits'],r['period']) for r in RESULTS}=={
        (mode,bits,period) for mode in range(4) for bits in [8,16] for period in [20,50]}
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}
    result=dict(scope='Separate SPI controller firmware on unchanged native chip: '
        'four clock modes, 8/16-bit words, periods20/50, both directions, CS completion '
        'barrier and independent sigrok decode. Not a maximum-speed or analog claim.',
        source_sha256=HASHES,cases=RESULTS,phase4_gate_complete=False)
    result['gate_level']=os.environ.get('GATES')=='yes'
    if result['gate_level']:
        netlist=Path(os.environ['NETLIST'])
        cells=Path(os.environ['PDK_ROOT'])/'ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog'
        result['netlist_sha256']=hashlib.sha256(netlist.read_bytes()).hexdigest()
        result['cell_models_sha256']={name:hashlib.sha256((cells/name).read_bytes()).hexdigest()
                                     for name in ['sg13cmos5l_stdcell.v','sg13cmos5l_udp.v']}
    Path(os.environ['TRIPWIRE_SPI_MODES_RESULT']).write_text(json.dumps(result,indent=2)+'\n')
