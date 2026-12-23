"""Pin-level P8/P38 regression for event/reset coinciding with LINKED_RX sample.

Oracle is derived from the external pad schedule, synchronizer delay, and
architectural word/event semantics. No RTL phase/count state is observed.
"""
import cocotb

from pinlib import DATA, EVENT, PAD, PinTb, encode, enum


# label, first length, second length, old phase, event offset to sample,
# stable-high qualifier, reset enable, MSB-first, intentionally omit that sample.
CASES = (
    ("before_from_second", 2, 1, 1, -1, False, True, True, False),
    ("coincident_from_second", 2, 1, 1, 0, False, True, True, False),
    ("after_from_second", 2, 1, 1, 1, False, True, True, False),
    ("coincident_from_first", 2, 1, 0, 0, False, True, True, False),
    ("coincident_completes_first", 1, 2, 1, 0, False, True, True, False),
    ("coincident_second_order", 2, 3, 1, 0, False, True, False, False),
    ("coincident_equal_lengths", 2, 2, 1, 0, False, True, True, False),
    ("coincident_full_width", 16, 1, 1, 0, False, True, True, False),
    ("coincident_stable_high_suppressed", 2, 1, 1, 0, True, True, True, False),
    ("event_one_after_stable_high", 2, 1, 1, 1, True, True, True, False),
    ("event_without_reset", 2, 1, 1, 0, False, False, True, False),
    ("reset_event_only", 2, 1, 1, 0, False, True, True, True),
    ("sample_only", 2, 1, 1, None, False, True, True, False),
)


def expected(samples, event_pad_clock, widths, qualified, reset, msb_first):
    """Batch oracle over logical sample edges and an independently scheduled A rise.

    Data word lengths alternate after word completion even if EVENT wins output
    on that edge. A reset event replaces that phase before consuming any sample.
    """
    phase, bits, out, conflict = 0, [], [], []
    next_free = 0
    b_edges = {edge for clock in samples for edge in (clock, clock + 4)}
    stable_high = any(clock < event_pad_clock < clock + 4 for clock in samples) if event_pad_clock is not None else False
    event = event_pad_clock if not qualified or (stable_high and event_pad_clock not in b_edges) else None
    clocks = set(samples) | ({event} if event is not None else set())
    for pad_clock in sorted(clocks):
        logical_clock = pad_clock + 2
        is_event = pad_clock == event
        if is_event:
            if logical_clock >= next_free:
                out.append((logical_clock, EVENT, 1))
                next_free = logical_clock + 2
            else:
                conflict.append(logical_clock)
            if reset:
                phase, bits = 0, []
        if pad_clock not in samples:
            continue
        bits.append(samples[pad_clock])
        if len(bits) == widths[phase]:
            ordered = bits if msb_first else reversed(bits)
            word = 0
            for bit in ordered:
                word = (word << 1) | bit
            if is_event or logical_clock < next_free:
                conflict.append(logical_clock)
            else:
                out.append((logical_clock, DATA, word))
                next_free = logical_clock + 2
            phase, bits = 1 - phase, []
    return out, conflict


def case_test(row):
    label, n0, n1, old_phase, offset, qual, reset, msb, skip = row

    async def simulation(dut):
        a, b = PAD["ui0"], PAD["ui1"]
        tb = PinTb(dut)
        cfg = encode(
            rxmode=enum("rxmode", "linked_rx"),
            order=int(msb),
            pin_a=a, pin_b=b,
            rx_nbits=n0, rx_nbits2=n1, ev_pin=enum("ev_pin", "a"),
            ev_edge=enum("ev_edge", "rise" if offset is not None else "none"),
            ev_qual=enum("ev_qual", 1 if qual else "none"),
            ev_reset=int(reset),
        )
        await tb.start(cfg, pads=0xffffff & ~(1 << a) & ~(1 << b))
        origin = 20 + 8 * (n0 if old_phase else 0)
        source = {20 + 8 * k: (k % 5 in (0, 2, 3)) for k in range(n0 if old_phase else 0)}
        source.update({origin + 8 * k: (k % 7 in (0, 1, 3, 4)) for k in range(2 * (n0 + n1) + 3) if not (k == 0 and skip)})
        event_clock = origin + offset if offset is not None else None
        # C also controls select; deliberately leave it unattached. A stays
        # low until the only requested event rise, except in sample-only
        # mode, where events are disabled and A carries arbitrary test data.
        if event_clock is not None:
            source = {clock: int(clock >= event_clock) for clock in source}
            tb.drive(event_clock, a, 1)
        for clock, bit in source.items():
            if event_clock is None:
                tb.drive(clock - 2, a, int(bit))
            tb.drive(clock, b, 1)
            tb.drive(clock + 4, b, 0)
        await tb.until(max(source) + 15)
        expect, conflict = expected(source, event_clock, (n0, n1), qual, reset, msb)
        actual = [(clock, tag, data >> 15 if tag == EVENT else data) for clock, tag, data in tb.loads]
        assert actual == expect, (label, "P7_TRANSCRIPT", actual, expect)
        assert not tb.takes and not any(r["late"] for r in tb.log), (label, "unexpected TX take/late")
        seen_overrun = [r["n"] for r in tb.log if r["ovr"]]
        if conflict:
            assert seen_overrun and seen_overrun[0] == conflict[0] + 1, (label, conflict, seen_overrun)
        else:
            assert not seen_overrun, (label, "unexpected overrun", seen_overrun)
        cocotb.log.info("P7-MATRIX %s transcript=%s expected_overrun_load_edges=%s", label, actual, conflict)

    return cocotb.test(name=f"test_{label}")(simulation)


for _row in CASES:
    globals()[f"test_{_row[0]}"] = case_test(_row)


@cocotb.test()
async def test_colliding_reset_event_while_producer_occupied(dut):
    """P19 intentionally drops the blocked event, not the next assembled word."""
    a, b = PAD["ui0"], PAD["ui1"]
    tb = PinTb(dut)
    await tb.start(encode(rxmode=enum("rxmode", "linked_rx"), order=1,
        pin_a=a, pin_b=b, rx_nbits=2, rx_nbits2=1,
        ev_pin=enum("ev_pin", "a"), ev_edge=enum("ev_edge", "rise"), ev_reset=1),
        pads=0xffffff & ~(1<<a) & ~(1<<b), sub_ready=False)
    for rise in (20, 28, 36, 44):
        tb.drive(rise, b, 1)
        tb.drive(rise + 4, b, 0)
    tb.drive(36, a, 1)
    tb.pokes[39] = {"sub_ready": 1}
    await tb.until(55)
    assert tb.log[38]["valid"] and not tb.log[38]["load"], "producer was not held at the event"
    assert tb.log[39]["ovr"] and not tb.log[38]["ovr"], "blocked EVENT did not set overrun"
    expected_loads = [(30, DATA, 0), (46, DATA, 3)]
    assert tb.loads == expected_loads, ("P7_TRANSCRIPT occupied", tb.loads, expected_loads)
    assert not tb.takes and not any(row["late"] for row in tb.log)
    cocotb.log.info("P7-MATRIX producer_occupied transcript=%s blocked_event_edge=38", tb.loads)
