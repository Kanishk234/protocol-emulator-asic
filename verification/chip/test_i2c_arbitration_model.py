"""Write-side arbitration and recovery on the independent chip model."""
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
from tripc.load import load
from tripsim import Chip
from tripsim.isa import TAG_EVENT,TAG_DATA,TAG_ERR
from i2c_arbitration_reference import Rival


@pytest.mark.parametrize(('program', 'period'), [
    ('i2c_controller_arbitration', 500),
    ('i2c_controller_arbitration', 124),
    ('i2c_controller_arbitration_1mhz', 50),
    ('i2c_controller_arbitration_1mhz', 125),
])
@pytest.mark.parametrize('loss_bit',range(8))
def test_arbitration_model(program, period, loss_bit):
    params = {'PERIOD': period}
    exact_profile = program == 'i2c_controller_arbitration_1mhz'
    if exact_profile:
        params['LOW'] = {50: 26, 125: 65}[period]
    image,_=compile_file(ROOT/'programs'/f'{program}.trw', params)
    chip=Chip();chip.settle_inputs(uio=255);load(chip,image)
    peer=Rival(loss_bit,period);ext=255;trace=[]
    def tick():
        nonlocal ext
        uo,out,oe=chip.outputs();bus=(~oe|out)&ext&255
        _,values=peer.step(uo,out,oe,bus)
        for b,v in values.items():ext=(ext|1<<b) if v else ext&~(1<<b)
        chip.uio_in=(~oe|out)&ext&255
        trace.append((chip.uio_in>>1&1,chip.uio_in&1))
        chip.step()
    chip.host_push(0,TAG_EVENT);chip.host_push(255,TAG_DATA)
    for _ in range(20000):
        tick()
        if chip.host_out:break
    assert list(chip.host_out)==[(TAG_ERR,1)]
    assert peer.falls==loss_bit+1
    chip.host_out.clear();peer.phase='continue'
    chip.host_push(0,TAG_EVENT)
    for _ in range(10000):
        tick()
        if peer.phase=='done':break
    assert peer.phase=='done'
    for v,t in [(0xA0,TAG_DATA),(0x5A,TAG_DATA),(0x8000,TAG_EVENT)]:chip.host_push(v,t)
    for _ in range(20000):
        tick()
        if peer.target.log and peer.target.log[-1]==('STOP',) and len(chip.host_out)==2:break
    assert peer.target.received==[0x5A],peer.target.log
    assert list(chip.host_out)==[(TAG_DATA,0)]*2
    assert not any(flags&2 for flags in chip.unit_flags),chip.unit_flags

    events=[(t,'STOP' if trace[t][1] else 'START') for t in range(1,len(trace))
        if trace[t][0] and trace[t-1][0] and trace[t][1]!=trace[t-1][1]]
    assert [kind for _,kind in events]==['START','STOP','START','STOP'],events
    assert events[2][0]-events[1][0]>=period,events
    if exact_profile:
        rises = [t for t in range(events[2][0] + 1, events[3][0])
                 if trace[t][0] and not trace[t - 1][0]]
        assert len(rises) == 19, rises
        for offset in (0, 9):
            byte_rises = rises[offset:offset + 9]
            assert [b - a for a, b in zip(byte_rises, byte_rises[1:])] == [period] * 8
