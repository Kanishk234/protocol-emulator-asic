"""Exercise native BITSYNC status storage behind a blocked RX producer."""
import cocotb
from pinlib import DATA, EVENT, PAD, PinTb, ctrl, encode, enum, q8


@cocotb.test()
async def test_refusal_then_sync_behind_blocked_producer(dut):
    tb = PinTb(dut)
    config = encode(
        txmode=enum("txmode", "bitsync"), rxmode=enum("rxmode", "bitsync"),
        pin_a=PAD["uo0"], pin_s=PAD["ui0"], pin_n=PAD["uo1"],
        idle=1, order=1, period=q8(8), sampleofs=q8(6),
        idle_bits=31, rx_nbits=1, nbits=15, oe_auto=1,
    )
    await tb.start(config, sub_ready=False)
    tb.send(ctrl("JAM", 2), ctrl("SYNC"), ctrl("SYNC"), at=10)
    await tb.until(50)
    assert [(tag, value) for _, tag, value in tb.loads] == [(EVENT, 0xC001)]
    tb.pokes[55] = {"sub_ready": 1}
    await tb.until(100)
    assert [(tag, value) for _, tag, value in tb.loads] == [(EVENT, 0xC001)] * 2
    tb.pokes[110] = {"sub_ready": 0}
    tb.send(ctrl("SYNC"), ctrl("JAM", 4), ctrl("SYNC"), (DATA, 0), at=300)
    await tb.until(350)
    assert [(tag, value) for _, tag, value in tb.loads] == [(EVENT, 0xC001)] * 3
    tb.pokes[355] = {"sub_ready": 1}
    await tb.until(380)
    assert [(tag, value) for _, tag, value in tb.loads] == [(EVENT, 0xC001)] * 3 + [(EVENT, 0x9001)]
    assert not any(row["late"] or row["ovr"] for row in tb.log)
    # Reset clears the retained status word after both events have drained.
    tb.pokes[385] = {"rst_n": 0}
    await tb.until(388)
    assert not tb.log[-1]["valid"]
