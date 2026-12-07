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


@cocotb.test()
@cocotb.parametrize(order=[0,1],lengths=[(2,1),(3,2),(8,1),(16,3)],
                    event_edge=['rise','fall'],sample_edge=['rise','fall'])
async def test_reset_sample_starts_full_first_phase(dut,order,lengths,event_edge,sample_edge):
    """An event/sample starts a new first-length word, for either edge polarity."""
    tb=PinTb(dut);a,b=PAD['ui0'],PAD['ui1']
    first,second=lengths
    initial_data=int(event_edge=='fall')
    inactive_clock=int(sample_edge=='fall')
    pads=(0xffffff & ~(1<<a) & ~(1<<b)) | (initial_data<<a) | (inactive_clock<<b)
    await tb.start(encode(rxmode=enum('rxmode','linked_rx'),order=order,pin_a=a,pin_b=b,
        rx_edge=enum('rx_edge',sample_edge),rx_nbits=first,rx_nbits2=second,
        ev_edge=enum('ev_edge',event_edge),ev_qual=enum('ev_qual','none'),ev_reset=1),pads=pads)
    # Complete phase 0, then change A exactly at the next raw sample edge.
    # Keep A stable thereafter, so that event is the only framing reset.
    for bit in range(2*first):
        edge=20+8*bit
        tb.drive(edge,b,1-inactive_clock)
        tb.drive(edge+4,b,inactive_clock)
    event_clock=20+8*first
    tb.drive(event_clock,a,1-initial_data)
    first_word=((1<<first)-1)*initial_data
    restarted_word=((1<<first)-1)*(1-initial_data)
    final_clock=20+8*(2*first-1)+2
    await tb.until(final_clock+9)
    expected=[(20+8*(first-1)+2,DATA,first_word),
              (event_clock+2,EVENT,1-initial_data),
              (final_clock,DATA,restarted_word)]
    observed=[(clock,tag,data>>15 if tag==EVENT else data) for clock,tag,data in tb.loads]
    assert observed==expected,(order,lengths,event_edge,sample_edge,observed,expected)
    assert not tb.takes
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
