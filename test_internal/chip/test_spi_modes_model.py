"""New SPI firmware recipes on the independent Python chip model first."""
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
from tripc.load import load
from tripsim import Chip
from tripsim.isa import TAG_DATA,TAG_EVENT
from spi_modes_reference import ModeTarget,recipe


def exercise(image,mode,bits,period):
    mask=(1<<bits)-1;values=[0,mask,mask//3,(0xA53C&mask)]
    first=0x5AA5&mask
    chip=load(Chip(),image)
    target=ModeTarget(mode,bits,first)
    chip.host_push(0,TAG_EVENT)
    for word in values:chip.host_push(word,TAG_DATA)
    chip.host_push(1,TAG_EVENT)
    for clock in range(20000):
        out=chip.outputs()[0]
        chip.ui_in=target.step(out&1,out>>1&1,out>>2&1)
        chip.step()
        if len(chip.host_out)==len(values) and chip.outputs()[0]>>2&1 and clock>100:break
    assert target.received==values,(mode,bits,period,target.received)
    assert list(chip.host_out)==[(TAG_DATA,w) for w in [first]+values[:-1]]
    assert chip.outputs()[0]&1==mode>>1, "SPI burst not finished before CS rises"


@pytest.mark.parametrize('mode',range(4))
@pytest.mark.parametrize('bits',[8,16])
@pytest.mark.parametrize('period',[20,50])
def test_spi_modes_model(mode,bits,period):
    image,_=compile_file(ROOT/'programs/spi_controller_modes.trw',recipe(mode,bits,period))
    exercise(image,mode,bits,period)


def test_prequeued_cs_requires_completion_barrier(tmp_path):
    text=(ROOT/'programs/spi_controller_modes.trw').read_text()
    assert text.count('then WAITCLK')==1
    path=tmp_path/'no_barrier.trw'
    path.write_text(text.replace('then WAITCLK','then IDLE'))
    image,_=compile_file(path,recipe(0,8,50))
    with pytest.raises(AssertionError,match='SPI burst not finished'):
        exercise(image,0,8,50)


def test_actual_default_spi_image():
    image,_=compile_file(ROOT/'programs/spi_controller_modes.trw')
    exercise(image,0,8,10)
