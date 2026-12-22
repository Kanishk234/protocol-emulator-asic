"""8E1 firmware on the independent model before native-chip adoption."""
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
from tripc.load import load
from tripsim import Chip
from tripsim.isa import TAG_DATA,TAG_ERR
from uart_parity_reference import encode,decode,frame


@pytest.mark.parametrize('baud',[9600,115200,460800,1000000])
def test_even_parity_model(baud):
    data=bytes([0,0xFF,0xA5,0x5A,0x80,1,0x7F,0xC3]);period=50_000_000/baud
    bad_parity={2,5};bad_stop={3}
    wave=encode(data,period,bad_parity,bad_stop)
    image,_=compile_file(ROOT/'programs/uart_even_parity.trw',{'BAUD':baud})
    chip=load(Chip(),image)
    for byte in data:chip.host_push(byte,TAG_DATA)
    tx=[]
    for n in range(len(wave)+round(12*period)):
        chip.ui_in=wave[n] if n<len(wave) else 1
        chip.step();tx.append(chip.outputs()[0]&1)
    expected=[(TAG_ERR,frame(byte,i in bad_parity,i in bad_stop))
              if i in bad_parity|bad_stop else (TAG_DATA,byte) for i,byte in enumerate(data)]
    assert list(chip.host_out)==expected
    assert decode(tx,period)==[(byte,True,True) for byte in data]
    assert all(not unit.stats['overruns'] for unit in chip.pins)
