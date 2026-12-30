"""One test for each fault of v1.1.0 in the pin units (BUGS #158 to #166, #172, #173, #182, #185 to #190, #210), and one of v1.2 (#211).

Each fault has a test that fails on the v1.1.0 source and passes here. The size=255, more=True, idle_bits=8, sample=10 and
a_status_takes_the_place cases are controls, which pass on both:

    make FULL=1 COCOTB_TEST_MODULES=test_fixed_faults                         # this branch
    make FULL=1 COCOTB_TEST_MODULES=test_fixed_faults SRC_DIR=<v1.1.0>/src
"""

import os

import cocotb

from pinlib import CTRL, DATA, ERR, EVENT, PAD, PinTb, ctrl, encode, enum, q8
from protomodels import hdlc
from test_pin_bs_b3 import flag_expect
from test_pin_bs_tx import BUS, PERIOD, START, bits_at, cfg, got, line_op, starts
from test_pin_full import PULSE, bits_of, pulse_actions
from test_pin_tx import SHIFT, UI1, UI2, UO0, check_wave, sck_falls, waveform

UI0 = PAD["ui0"]
FULL = int(os.environ.get("FULL", "0"))
FAST = 8                                                # clocks per bit, for the long frames


def hdlc_cfg(period=PERIOD, **over):
    return cfg(**{**dict(order=0, tx_lentok=0, stuff_lvl=enum("stuff_lvl", 1), crc_width=16, crc_poly=0x1021,
                         crc_init=0xFFFF, crc_xor=0xFFFF, crc_res=0x1D0F, idle_bits=8, period=q8(period),
                         sampleofs=q8(period // 2), sjw=q8(period // 4), delim=enum("delim", "flag")), **over})


async def receive(dut, words, line, period=PERIOD):
    tb = PinTb(dut)
    await tb.start(words, pads=0xFFFFFF)
    at = tb.n + 12 * period
    tb.drive_bits(at, BUS, line, period)
    tb.drive(at + len(line) * period, BUS, 1)
    await tb.until(at + (len(line) + 12) * period)
    return tb


@cocotb.test(skip=not FULL)
@cocotb.parametrize(size=[254, 255])
async def test_158_frame_of_2048_bits_ends(dut, size):
    """254 data bytes and the FCS are 2,048 bits. The frame must end, and the next one must not join it."""
    frames = [[(7 * i + 1) & 0xFF for i in range(size)], [0x12, 0x34]]
    tb = await receive(dut, hdlc_cfg(FAST), hdlc.encode(frames, flags_between=1), FAST)
    assert got(tb) == flag_expect(frames)


@cocotb.test(skip=not FULL)
async def test_158_crc_skip_in_a_long_frame(dut):
    """With CRC_SKIP = 16 the first two bytes stay out of the CRC, also when the frame is longer than 2,048 bits."""
    header, body = [0xAA, 0x01], [(5 * i + 3) & 0xFF for i in range(258)]
    fcs = hdlc.fcs16(body) ^ 0xFFFF
    data = header + body + [fcs & 0xFF, fcs >> 8]
    line = hdlc.FLAG + hdlc.stuff(hdlc.bits_of(data)) + hdlc.FLAG
    tb = await receive(dut, hdlc_cfg(FAST, crc_skip=16), line, FAST)
    assert got(tb) == [(DATA, byte) for byte in data] + [(EVENT, 0)]


@cocotb.test()
async def test_159_pulse_words_join_with_one_clock_ticks(dut):
    """PRESC = 1: the second word starts exactly where the first one ends (P17)."""
    if not FULL:
        return
    tb, symbols = PinTb(dut), {0: (1, 3, 5), 1: (1, 6, 2)}
    await tb.start(encode(txmode=PULSE, idle=0, pin_a=UO0, presc=0, nbits=7, sym0_first=1, sym0_t1=3, sym0_t2=5,
                          sym1_first=1, sym1_t1=6, sym1_t2=2))
    tb.send((DATA, 0xA4), (DATA, 0x3C), (DATA, 0x81), at=10)          # the words end in a 1, a 0 and a 1
    actions, end = [], 11
    for word in (0xA4, 0x3C, 0x81):
        more, end = pulse_actions(end, bits_of(word, 8), symbols, 1)
        actions += more
    await tb.until(end + 20)
    check_wave(tb, UO0, waveform(actions + [(end, 0)], 0, 5, end + 20))


@cocotb.test()
async def test_160_setn_rx_inside_a_word_waits_for_idle(dut):
    """P37: after a SETN rx in the middle of a word, SHIFT_RX waits for the idle level and then a start edge."""
    tb = PinTb(dut)
    await tb.start(encode(rxmode=enum("rxmode", "shift_rx"), pin_a=UI0, idle=1, autorearm=1, period=q8(10),
                          sampleofs=q8(15), rx_nbits=8))
    tb.drive(30, UI0, 0)
    tb.send(ctrl("SYNC"), ctrl("SETN", 1 << 5 | 8), at=70)
    tb.drive(300, UI0, 1)
    tb.drive_bits(350, UI0, [0] + bits_of(0x5A, 8) + [1], 10)
    await tb.until(500)
    assert got(tb) == [(DATA, 0x5A)]


@cocotb.test()
async def test_160_setn_rx_while_waiting_does_not_hide_the_next_start(dut):
    """P37: a SETN rx changes nothing for a receiver that already waits: a start edge one clock later still counts."""
    tb = PinTb(dut)
    sets, edges = [], []

    def watch(tb):
        rx = dut.u_unit.u_rx
        if int(rx.rxset.value):
            sets.append(tb.n)
        if not int(rx.a_in.value) and int(rx.a_prev.value):
            edges.append(tb.n)
    tb.hook = watch
    await tb.start(encode(rxmode=enum("rxmode", "shift_rx"), pin_a=UI0, idle=1, autorearm=1, period=q8(10),
                          sampleofs=q8(15), rx_nbits=8))
    offsets = range(-6, 12)
    for i, k in enumerate(offsets):                      # a word of zeros, so that no edge inside it starts another
        tb.send(ctrl("SYNC"), ctrl("SETN", 1 << 5 | 8), at=100 + 200 * i)
        tb.drive_bits(100 + 200 * i + k, UI0, [0] + bits_of(0, 8) + [1], 10)
    await tb.until(100 + 200 * len(offsets))
    after = [edge - at for at, edge in zip(sets, edges, strict=True)]
    assert 0 in after and 1 in after
    assert got(tb) == [(DATA, 0)] * sum(d > 0 for d in after)


@cocotb.test(skip=not FULL)
async def test_161_stuff_error_counts_from_one(dut):
    """Six equal bits at the start of a frame: the sixth line bit is the error."""
    tb = await receive(dut, cfg(crc_width=0), [0] * 6 + [1] * 14)
    assert got(tb) == [(ERR, 0x1006)]


@cocotb.test(skip=not FULL)
async def test_162_no_words_before_the_first_flag(dut):
    """Noise on an idle HDLC line gives nothing. The frame after it is received."""
    noise = [0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0]
    tb = await receive(dut, hdlc_cfg(), noise + [1] * 12 + hdlc.encode([[0x55, 0x0F]], flags_between=1))
    assert got(tb) == flag_expect([[0x55, 0x0F]])


@cocotb.test(skip=not FULL)
async def test_163_first_bit_of_a_frame_can_resync(dut):
    """The bit before the frame was resynchronised. The first bit of the frame still has its own resync (P22)."""
    tb, seen = PinTb(dut), {}
    engine = dut.u_unit.g_bs.u_bs

    def record(tb):
        seen[tb.n] = int(engine.in_frame.value), int(engine.rs_done.value)
    tb.hook = record
    await tb.start(cfg(stuff_n=0, crc_width=0, idle_bits=1, resync=enum("resync", "both"), sjw=q8(PERIOD - 1),
                       sampleofs=q8(PERIOD // 2)), pads=0xFFFFFF & ~(1 << BUS))
    at = tb.n + 5 * PERIOD
    tb.drive(at, BUS, 1)                                # an edge: this bit is resynchronised, and makes the bus idle
    tb.drive(at + PERIOD // 2 + 5, BUS, 0)              # a frame starts in the same bit
    await tb.until(at + 2 * PERIOD)
    before = [seen[n] for n in range(at + 3, at + PERIOD // 2)]
    first = next(n for n in range(at + PERIOD // 2 + 5, at + 2 * PERIOD) if seen[n][0])
    assert before[-1][1] == 1 and seen[first] == (1, 0), (before, seen[first])


@cocotb.test(skip=not FULL)
async def test_164_one_word_waits_for_the_producer(dut):
    """The second word waits while the first is still unread. It is loaded, in order, when there is room (P26)."""
    tb, words = PinTb(dut), [0x55, 0x33, 0x0F]
    await tb.start(cfg(stuff_n=0, crc_width=0), sub_ready=False, pads=0xFFFFFF)
    at = tb.n + 14 * PERIOD
    tb.drive_bits(at, BUS, [b for word in words for b in reversed(bits_of(word, 8))] + [1], PERIOD)
    tb.pokes.setdefault(at + 20 * PERIOD, {})["sub_ready"] = 1
    await tb.until(at + 30 * PERIOD)
    assert got(tb) == [(DATA, word) for word in words]
    assert not any(row["ovr"] for row in tb.log)


@cocotb.test(skip=not FULL)
async def test_164_two_words_do_not_wait(dut):
    """Only one waits. The third is lost and flagged."""
    tb = PinTb(dut)
    await tb.start(cfg(stuff_n=0, crc_width=0), sub_ready=False, pads=0xFFFFFF)
    at = tb.n + 14 * PERIOD
    tb.drive_bits(at, BUS, [b for word in (0x55, 0x33, 0x0F) for b in reversed(bits_of(word, 8))] + [1], PERIOD)
    tb.pokes.setdefault(at + 28 * PERIOD, {})["sub_ready"] = 1
    await tb.until(at + 34 * PERIOD)
    assert got(tb) == [(DATA, 0x55), (DATA, 0x33)] and tb.log[-1]["ovr"]


@cocotb.test(skip=not FULL)
async def test_164_a_status_takes_the_place_of_a_waiting_word(dut):
    """v1.1.0 kept the waiting place for a status, and the CAN program needs that: its ACK report must not be lost
    because a slow host left a word waiting."""
    tb = PinTb(dut)
    await tb.start(cfg(stuff_n=0, crc_width=0), sub_ready=False, pads=0xFFFFFF)
    at = tb.n + 14 * PERIOD
    tb.send((CTRL, 0xB002), at=at - PERIOD)                                       # listen-only ...
    tb.drive_bits(at, BUS, [b for word in (0x55, 0x33) for b in reversed(bits_of(word, 8))] + [1], PERIOD)
    tb.send((CTRL, 0x5000), at=at + 18 * PERIOD)                                  # ... so this SYNC is refused
    tb.pokes.setdefault(at + 22 * PERIOD, {})["sub_ready"] = 1
    await tb.until(at + 28 * PERIOD)
    assert got(tb)[:2] == [(DATA, 0x55), (EVENT, 0xC001)] and tb.log[-1]["ovr"]


@cocotb.test()
async def test_165_reply_taken_at_the_deselect_is_whole(dut):
    """Chip select ends while the last bit of a byte is still on the pin, and the next reply arrives in that very
    clock. Its first bit must be on the pin for the next selection (P9, P15)."""
    tb = PinTb(dut)
    await tb.start(encode(txmode=SHIFT, idle=1, order=1, nbits=7, tx_preload=1, pin_a=UO0, pin_b=UI1,
                          tx_edge=enum("tx_edge", "fall"), pin_c=UI2, c_active=0), pads=0xFFFFFD & ~(1 << UI2))
    tb.send((DATA, 0xC3), at=5)
    falls = sck_falls(tb, UI1, 20, 7)                   # the last bit goes out on the 7th; the byte is not finished
    deselect = falls[-1] + 10
    tb.drive(deselect - 2, UI2, 1)
    tb.send((DATA, 0x5A), at=deselect)
    tb.drive(deselect + 20, UI2, 0)
    second = sck_falls(tb, UI1, deselect + 40, 7)
    await tb.until(second[-1] + 6)
    seen = [tb.line(UO0, clock) for clock in [second[0] - 2] + [fall + 3 for fall in second]]
    assert seen == [0x5A >> (7 - i) & 1 for i in range(8)], seen


@cocotb.test(skip=not FULL)
@cocotb.parametrize(more=[False, True])
async def test_166_no_stuff_bit_without_a_follower(dut, more):
    """D-061: five 1s at the very end get no stuff bit. With one more bit behind them they do."""
    tb = PinTb(dut)
    await tb.start(cfg(crc_width=0), pads=0xFFFFFF)
    tokens = [ctrl("SYNC"), line_op(stuff=True), (DATA, 5 << 12 | 0b011111)] + [(DATA, 0)] * more
    tb.send(*tokens, at=tb.n + 1)
    await tb.until_taken(len(tokens))
    await tb.settle(30 * PERIOD)
    want = [0, 1, 1, 1, 1, 1] + ([0, 0] if more else [1, 1]) + [1, 1]
    assert bits_at(tb, starts(tb)[0], 10) == want
    assert got(tb)[0] == START


@cocotb.test()
async def test_172_second_sample_in_a_clock_is_flagged(dut):
    """P38: one bit per clock. The second SAMPLE is dropped, and OVERRUN tells."""
    tb = PinTb(dut)
    await tb.start(encode(pin_a=UI0, rx_nbits=1))
    tb.send(ctrl("SYNC"), ctrl("SAMPLE", 5), ctrl("SAMPLE", 0), at=10)
    await tb.until(40)
    assert got(tb) == [(DATA, 1)] and tb.log[-1]["ovr"]


@cocotb.test(skip=not FULL)
async def test_173_jam_with_only_bit_0_is_ignored(dut):
    """P28: `JAM` [0] without [4] does nothing."""
    tb = PinTb(dut)
    await tb.start(cfg(), pads=0xFFFFFF)
    tb.send(ctrl("JAM", 0x301), at=20)
    await tb.until_taken(1)
    await tb.settle(10 * PERIOD)
    assert all(tb.line(BUS, n) for n in range(5, tb.n - 1))


@cocotb.test(skip=not FULL)
async def test_182_our_own_frame_starts_at_a_whole_clock(dut):
    """P21: the bit clock starts anew with our first bit, so every frame has the same edges, whatever came before."""
    tb, bit = PinTb(dut), 20 * 256 + 85                 # 20.33 clocks for each bit
    await tb.start(cfg(period=bit, crc_width=0, stuff_n=0), pads=0xFFFFFF)
    for i in range(6):
        tb.send(ctrl("SYNC"), (DATA, 11 << 12 | 0b010101010101), at=tb.n + 1)
        await tb.until_taken(2 * (i + 1))
        await tb.settle(28 * 21 + 3 * i)
    wave = [r["line"] >> BUS & 1 for r in tb.log]
    edges = [n for n in range(1, len(wave)) if wave[n] != wave[n - 1]]
    frames = [edges[i:i + 12] for i in range(0, len(edges), 12)]
    assert len(frames) == 6
    for frame in frames:
        assert [n - frame[0] for n in frame] == [k * bit >> 8 for k in range(12)]


def verdicts(tb, since, until):
    return [d for n, tag, d in tb.loads if since <= n < until and tag == EVENT and not d >> 15]


@cocotb.test(skip=not FULL)
async def test_185_a_frame_length_is_used_or_late(dut):
    """P24: `FRAME` 12, taken in any clock around bit 12, gives the verdict or sets LATE, never neither."""
    tb, size, seen = PinTb(dut), 36 * PERIOD, []
    await tb.start(cfg(crc_width=0, stuff_n=0), pads=0xFFFFFF)
    offsets = range(-PERIOD, PERIOD)
    base = tb.n + 14 * PERIOD
    for i, k in enumerate(offsets):
        at = base + i * size
        tb.drive_bits(at, BUS, [0, 1] * 9 + [1], PERIOD)
        tb.send(ctrl("FRAME", 12), at=at + 12 * PERIOD + k)
        tb.pokes[at - 5], tb.pokes[at - 4] = {"clr_late": 1}, {"clr_late": 0}
    await tb.until(base + len(offsets) * size)
    for i, k in enumerate(offsets):
        at = base + i * size
        seen.append((len(verdicts(tb, at, at + size - 10)), tb.log[at + size - 10]["late"]))
    assert set(seen) == {(1, 0), (0, 1)}, dict(zip(offsets, seen, strict=True))


@cocotb.test(skip=not FULL)
async def test_186_a_length_for_the_next_frame_is_kept(dut):
    """`FRAME` [11], taken in any clock around the start of a frame, counts for this frame or for the next one."""
    tb, size = PinTb(dut), 36 * PERIOD
    await tb.start(cfg(crc_width=0, stuff_n=0), pads=0xFFFFFF)
    offsets = range(-8, 12)
    base = tb.n + 14 * PERIOD
    for i, k in enumerate(offsets):
        at = base + 2 * i * size
        for start in (at, at + size):
            tb.drive_bits(start, BUS, [0, 1] * 9 + [1], PERIOD)
        tb.send(ctrl("FRAME", 1 << 11 | 12), at=at + k)
    await tb.until(base + 2 * len(offsets) * size)
    seen = {k: tuple(len(verdicts(tb, at, at + size)) for at in (base + 2 * i * size, base + (2 * i + 1) * size))
            for i, k in enumerate(offsets)}
    assert set(seen.values()) == {(1, 0), (0, 1)}, seen


@cocotb.test(skip=not FULL)
@cocotb.parametrize(idle_bits=[7, 8])
async def test_187_an_abort_is_reported_before_the_bus_is_idle(dut, idle_bits):
    """P20, P27: seven 1s abort the frame, also if the seventh one makes the bus idle."""
    tb = await receive(dut, hdlc_cfg(idle_bits=idle_bits), hdlc.FLAG + [0, 1, 0, 0, 1, 0, 1, 1, 0, 0] + [1] * 12)
    assert [(t, d if t == DATA else d >> 12) for t, d in got(tb)] == [(DATA, 0xD2), (ERR, 2)]


@cocotb.test(skip=not FULL)
@cocotb.parametrize(sample=[10, 20.9 - 1 / 256])
async def test_188_an_armed_jam_fires_once(dut, sample):
    """P28: nobody answers our fifth 1 (readback mode 2), and one bit later the sixth 1 is a stuff error. With the sample
    point in the last clock of a bit, the second error comes in the very clock in which the JAM starts."""
    tb, bit = PinTb(dut), 20.9
    await tb.start(cfg(period=q8(bit), crc_width=0, sampleofs=q8(sample)), pads=0xFFFFFF)
    tb.send(ctrl("JAM", 2 << 8 | 1 << 4), ctrl("SYNC"), (DATA, 4 << 12 | 0b01111), ctrl("LINE", 2), (DATA, 1), at=tb.n + 1)
    await tb.until_taken(5)
    await tb.settle(40 * PERIOD)
    low = sum(not r["line"] >> BUS & 1 for r in tb.log)
    assert round(low / bit) == 1 + 3, low / bit          # our 0 and the JAM


@cocotb.test()
async def test_189_a_very_old_cursor_moves_up_to_a_whole_tick(dut):
    """P32: the cursor is older than 32,767 ticks, by any number of clocks. After nine long GAPs the level comes at the same time."""
    tb, presc, seen = PinTb(dut), 2, []
    await tb.start(encode(txmode=enum("txmode", "level"), pin_a=UO0, idle=0, presc=presc - 1))
    for extra in range(presc):
        since = tb.n + 1
        tb.send(ctrl("LEVEL", 0), ctrl("SYNC"), ctrl("GAP", 0), at=since)
        tb.hook = lambda tb, start=since + 20: tb.n == start and setattr(dut.u_unit.u_tx.eq, "value", 32_760)
        at = since + 20 + 40 * presc + extra
        tb.send(*[ctrl("GAP", 4095)] * 9, ctrl("LEVEL", 1 << 11), at=at)
        await tb.until(at + (9 * 4095 - 32767) * presc + 40)
        first = next(n for n, _, d in tb.takes if n >= at)
        seen.append(next(n for n in range(first, tb.n) if tb.line(UO0, n)) - first)
    assert len(set(seen)) == 1 and 0 <= seen[0] - presc * (9 * 4095 - 32767) <= 1, seen


@cocotb.test()
async def test_190_a_gap_between_two_clk_tokens_counts(dut):
    """P34: `CLK` 1, `GAP` 60, `CLK` 1 in clocks after each other. The pause is there, whenever the tokens come."""
    tb = PinTb(dut)
    await tb.start(encode(txmode=enum("txmode", "clkgen"), pin_a=UO0, idle=0, period=q8(3)))
    pauses = []
    for i in range(12):
        since = tb.n + 1
        tb.send(ctrl("SYNC"), ctrl("CLK", 1), at=since)
        tb.send(ctrl("GAP", 60), ctrl("CLK", 1), at=since + i)
        await tb.until(since + 160)
        wave = [tb.line(UO0, n) for n in range(since, since + 160)]
        rises = [n for n in range(1, 160) if wave[n] and not wave[n - 1]]
        pauses.append(rises[1] - rises[0])
    assert all(62 <= pause <= 64 for pause in pauses), pauses


@cocotb.test(skip=not FULL)
@cocotb.parametrize(cut=list(range(8)))
async def test_210_flags_from_before_the_start(dut, cut):
    """P27: the other side sends flags all the time, and the unit starts in the middle of one. No idle level comes first."""
    frames = [[0x12, 0x34], [0x56, 0x78, 0x9A], [0xBC]]
    tb = PinTb(dut)
    await tb.start(hdlc_cfg(), pads=0xFFFFFF)
    line = (hdlc.FLAG * 6)[cut:] + hdlc.encode(frames, flags_between=3)[20:]      # without its idle level
    tb.drive_bits(tb.n + 1, BUS, line, PERIOD)
    await tb.until(tb.n + (len(line) + 12) * PERIOD)
    assert got(tb) == flag_expect(frames)


@cocotb.test(skip=not FULL)
@cocotb.parametrize(n=[16, 32])
async def test_211_the_next_frame_after_frame_n(dut, n):
    """P24, P27: `FRAME` ends the first frame after n bits (n = 32 is the whole frame). The next frames arrive in full."""
    frames = [[0x12, 0x34], [0x56], [0x78, 0x9A]]
    tb = PinTb(dut)
    await tb.start(hdlc_cfg(), pads=0xFFFFFF)
    tb.send(ctrl("FRAME", 0x800 | n))
    line = hdlc.encode(frames, flags_between=1)
    tb.drive_bits(tb.n + 1, BUS, line, PERIOD)
    await tb.until(tb.n + (len(line) + 12) * PERIOD)
    fcs = hdlc.fcs16(frames[0]) ^ 0xFFFF
    first = [(DATA, 0x12), (ERR, 0x34)] if n == 16 else [(DATA, 0x12), (DATA, 0x34), (DATA, fcs & 0xFF), (EVENT, fcs >> 8)]
    assert got(tb) == first + flag_expect(frames[1:])
