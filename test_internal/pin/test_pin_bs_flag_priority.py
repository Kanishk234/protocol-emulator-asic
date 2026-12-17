"""P27: pending flag/abort takes precedence over ordinary run stuffing."""

import cocotb

from pinlib import DATA, ERR, EVENT, PAD, PinTb, encode, enum, q8


@cocotb.test()
@cocotb.parametrize(stuff_n=[7, 14, 15], order=[0, 1], abort=[False, True])
async def test_pending_flag_priority(dut, stuff_n, order, abort):
    """Use external NRZ samples and score only observable producer tokens."""
    tb = PinTb(dut)
    pin = PAD["ui0"]
    await tb.start(
        encode(
            txmode=enum("txmode", "bitsync"),
            rxmode=enum("rxmode", "bitsync"),
            pin_a=pin,
            idle=1,
            order=order,
            rx_nbits=16,
            stuff_n=stuff_n,
            delim=enum("delim", "flag"),
            period=q8(8),
            sampleofs=q8(6),
            idle_bits=31,
        ),
        pads=0xFFFFFF,
    )
    flag = [0] + [1] * (stuff_n + 1) + [0]
    payload = [int(bit) for bit in "1010010101011010"] * 3
    recovery = [int(bit) for bit in "0101001001101010"] * 3
    word = 0xA55A if order else 0x5AA5
    next_word = 0x526A if order else 0x564A
    if abort:
        # The (N+1)th and (N+2)th ones are not payload. At abort the
        # last of 48 payload bits still sits in the (N+1)-bit holdback:
        # only 47 bits are committed, so two complete words precede ERR.
        # The (N+2)th one is at zero-based line index 48+N+1.
        # 64 alternating samples while aborted can't publish more DATA.
        stream = flag + payload + [1] * (stuff_n + 2) + [0, 1] * 32 + flag + recovery + flag
        want = [(DATA, word)] * 2 + [(ERR, 0x2000 | (48 + stuff_n + 1))]
    else:
        stream = flag + payload + flag + recovery + flag
        want = [(DATA, word)] * 3 + [(EVENT, 0)]
    want += [(DATA, next_word)] * 3 + [(EVENT, 0)]
    for i, bit in enumerate(stream):
        tb.drive(300 + i * 8, pin, bit)
    tb.drive(300 + len(stream) * 8, pin, 1)
    await tb.until(300 + (len(stream) + 35) * 8)
    got = [(tag, word) for _, tag, word in tb.loads]
    assert got == want, f"got={got}, want={want}"
    assert not tb.takes and all(not row["late"] and not row["ovr"] for row in tb.log)
