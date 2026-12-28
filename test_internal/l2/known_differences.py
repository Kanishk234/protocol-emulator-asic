"""Where the chip on this branch still differs from the specification, for tests that compare it with the model."""


def apply_known_differences(chip):
    """Make the model behave like the chip where docs/BUGS.md says that they differ, so that a known difference does
    not hide a new one. The model itself stays as the specification describes it."""
    for each in chip.pins:
        def keep_clocks(now, unit=each):          # BUGS #189: a very old cursor keeps its clocks inside the tick
            presc = unit.cfg.presc << 8
            floor = (now << 8) - 32767 * presc
            if unit.cursor_q8 < floor:
                unit.cursor_q8 = floor - ((floor >> 8) - (unit.cursor_q8 >> 8) << 8) % presc + (unit.cursor_q8 & 255)
        each._cursor_floor = keep_clocks
    engine = chip.pins[0].bs
    if engine is not None:
        begin, clock = engine._start_frame, engine.step
        waiting = [False]

        def keep_fraction(now_q8):                # BUGS #182: our own frame starts at the exact bit boundary
            own_start = waiting[0] and not engine.newframe
            begin(engine.t + engine.P if own_start else now_q8)
        engine._start_frame = keep_fraction

        def note_waiting_frame(now, level, b=None):
            waiting[0] = engine.newframe
            clock(now, level, b)
        engine.step = note_waiting_frame
