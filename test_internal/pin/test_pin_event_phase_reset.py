"""P8/P38: concurrent event-reset/sample must retain phase zero after the edge."""
import cocotb
from pinlib import DATA,EVENT,PAD,PinTb,encode,enum


@cocotb.test()
@cocotb.parametrize(nbits=[2,8,16],secondary=[1,5],order=[0,1])
async def test_event_sample_restarts_two_phase_position(dut,nbits,secondary,order):
    tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1']
    await tb.start(encode(rxmode=enum('rxmode','linked_rx'),order=order,pin_a=a,pin_b=b,
        rx_nbits=nbits,rx_nbits2=secondary,ev_edge=enum('ev_edge','rise'),ev_qual=enum('ev_qual','none'),ev_reset=1),pads=0xffffff & ~(1<<a) & ~(1<<b))
    # Complete phase 0, then reset framing on the first sample of phase 1.
    # Both bit orders must restart a full primary-length word at that edge.
    for rise in range(20,20+16*nbits,8):
        tb.drive(rise,b,1);tb.drive(rise+4,b,0)
    tb.drive(20+8*nbits,a,1)
    await tb.until(20+16*nbits+7)
    expected=[(22+8*(nbits-1),DATA,0),(22+8*nbits,EVENT,1),
        (22+8*(2*nbits-1),DATA,(1<<nbits)-1)]
    observed=[(clock,tag,(data>>15) if tag==EVENT else data) for clock,tag,data in tb.loads]
    assert observed==expected,(observed,expected)
    assert not tb.takes
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
