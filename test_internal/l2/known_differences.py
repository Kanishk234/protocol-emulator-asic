"""Where the released chip differs from the specification, for tests that compare it with the model."""
import tripwire_spec as S


def apply_known_differences(chip):
    """Make the model of U0 behave like the released chip where docs/BUGS.md says that they differ, so that a
    known difference does not hide a new one. The model itself stays as the specification describes it."""
    unit = chip.pins[0]
    if unit.cfg.txmode == "pulse" and unit.cfg.presc == 1:
        ready = unit._tx_ready

        def one_clock_late(now):                  # BUGS #159
            ending = any(kind == "send" and edge == now + 1 for edge, kind, _ in unit.actions)
            second_level_now = any(kind == "sbit" and edge == now for edge, kind, _ in unit.actions)
            return ready(now) and (second_level_now or not ending)
        unit._tx_ready = one_clock_late
    for each in chip.pins:
        def keep_clocks(now, unit=each):          # BUGS #189: a very old cursor keeps its clocks inside the tick
            presc = unit.cfg.presc << 8
            floor = (now << 8) - 32767 * presc
            if unit.cursor_q8 < floor:
                unit.cursor_q8 = floor - ((floor >> 8) - (unit.cursor_q8 >> 8) << 8) % presc + (unit.cursor_q8 & 255)
        each._cursor_floor = keep_clocks
    engine = unit.bs
    if engine is not None:
        emit = engine._emit

        def frame_token(tag, data):
            if tag == S.TAGS["EVENT"] and data >> 15:
                return emit(tag, data)            # a status token may wait for the producer, as in the model
            if tag == S.TAGS["ERR"] and data >> 12:
                data -= 1                         # BUGS #161: nnn in ERR 0x1nnn and 0x2nnn counts from 0
            if unit.rx_prod.free() and unit.rx_prod._load is None:
                engine.out.appendleft((tag, data))
            else:
                unit.flags["OVERRUN"] = 1         # BUGS #164: a word or verdict never waits
        engine._emit = frame_token
        step = engine.step

        def keep_resync_flag(now, level, b=None):  # BUGS #163: a hard sync leaves "resynced" as it was
            waiting, flag = not engine.in_frame, engine.resynced
            hard_sync = engine.prev is not None and level != engine.prev and level != engine.rec
            step(now, level, b)
            if waiting and engine.in_frame and hard_sync:
                engine.resynced = flag
        engine.step = keep_resync_flag
        accept = engine.accept

        def jam_with_bit_0(now, port, cmds):      # BUGS #173: JAM [0] without [4] is not ignored
            head = port.head() if port is not None and port.avail() else (None, 0)
            jam = head[0] == S.TAGS["CTRL"] and head[1] >> 12 == cmds["JAM"] and head[1] & 0x17 == 1
            accept(now, port, cmds)
            if jam and not engine.tx_off and not (engine.own and engine.in_frame):
                engine.jam = [head[1] >> 5 & 1, (head[1] >> 8 & 15) + 1, (head[1] >> 6 & 3) + 1, False]
        engine.accept = jam_with_bit_0
    if engine is not None and unit.cfg.delim == "flag":
        start = engine._start_frame

        def no_opening_flag(now_q8):              # BUGS #162
            start(now_q8)
            engine.hunting = False
        engine._start_frame = no_opening_flag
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
