"""Directed fence controls; assertions refer only to pin/consumer interfaces."""
import cocotb
from pinlib import DATA, EVENT, PAD, PinTb, encode, enum


@cocotb.test()
async def lost_delimiter_stays_fenced_until_new_admitted_boundary(dut):
    tb = PinTb(dut)
    sda, scl = PAD["ui0"], PAD["ui1"]
    await tb.start(encode(
        pin_a=sda, pin_b=scl, idle=1, order=1, nbits=0, rx_nbits=1, rx_nbits2=1,
        txmode=enum("txmode", "shift"), tx_edge=enum("tx_edge", "fall"),
        rxmode=enum("rxmode", "linked_rx"), rx_edge=enum("rx_edge", "rise"),
        ev_edge=enum("ev_edge", "both"), ev_qual=enum("ev_qual", 1), ev_reset=1),
        sub_ready=False)
    tb.send((DATA, 0), at=5)  # loaded, but no SCL fall yet
    tb.drive(8, sda, 0)       # delimiter #1 fills the blocked RX producer
    tb.drive(16, sda, 1)      # delimiter #2 must supersede #1 even though lost
    tb.pokes[30] = dict(sub_ready=1)
    for fall, rise in ((34, 39), (44, 49), (91, 96), (101, 106)):
        tb.drive(fall, scl, 0)
        tb.drive(rise, scl, 1)
    tb.send((DATA, 0), at=59)  # obsolete reply after first post-lost-boundary word
    tb.drive(68, scl, 0)
    tb.drive(73, scl, 1)
    tb.drive(81, sda, 0)      # delimiter #3 is admitted, then fully fresh word
    tb.send((DATA, 0), at=115)
    tb.drive(125, scl, 0)
    await tb.until(135)

    events = [entry for entry in tb.loads if entry[1] == EVENT]
    words = [entry for entry in tb.loads if entry[1] == DATA]
    assert [clock for clock, _, _ in events] == [10, 83]
    assert words[0][0] < 59 < events[1][0] < words[-1][0] < 115
    assert tb.log[20]["ovr"], "blocked physical delimiter must be observable"
    assert tb.takes == [(5, DATA, 0), (59, DATA, 0), (115, DATA, 0)]
    assert all(x["a"] == 1 for x in tb.log[:128]), "expired response reached pad"
    assert tb.log[128]["a"] == 0, "fresh response did not reach pad"
