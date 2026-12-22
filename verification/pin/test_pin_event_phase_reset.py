"""P8/P38: concurrent event-reset/sample must retain phase zero after the edge."""
import cocotb
from pinlib import DATA,EVENT,PAD,PinTb,encode,enum


@cocotb.test()
async def test_event_sample_restarts_two_phase_position(dut):
    tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1']
    await tb.start(encode(rxmode=enum('rxmode','linked_rx'),order=1,pin_a=a,pin_b=b,
        rx_nbits=2,rx_nbits2=1,ev_edge=enum('ev_edge','rise'),ev_qual=enum('ev_qual','none'),ev_reset=1),pads=0xffffff & ~(1<<a) & ~(1<<b))
    # Two zeros complete phase 0. A synchronized SDA rise on the third SCL
    # rise resets framing and samples the first one of a new two-bit word.
    for rise in [20,28,36,44]:
        tb.drive(rise,b,1);tb.drive(rise+4,b,0)
    tb.drive(36,a,1)
    await tb.until(55)
    expected=[(30,DATA,0),(38,EVENT,1),(46,DATA,3)]
    observed=[(clock,tag,(data>>15) if tag==EVENT else data) for clock,tag,data in tb.loads]
    assert observed==expected,(observed,expected)
    assert not tb.takes
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
