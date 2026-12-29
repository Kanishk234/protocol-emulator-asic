"""Pin units U0..U5 (ARCHITECTURE.md §7): a TX half (consumer) and an RX half (producer).

Modelled (general primitives, DECISIONS D-012/D-013):
- TX: LEVEL/OE/GAP/SYNC/SETN/CLK commands; DATA shifted at PERIOD (timed) or on edges of
  pin B (linked, optional preload); CLKGEN; tag filter; optional length-in-token.
- RX: SHIFT_RX (timed from a start edge) or LINKED_RX (sample A on an edge of B), with
  one- or two-phase word framing and optional echo suppression; plus an event generator
  (edges of A, optionally qualified by B's level) that covers edge timestamps and I2C
  START/STOP alike.
Also CLKGEN STRETCH, PULSE symbols (D-019), carrier (D-024) and BITSYNC (bitsync.py, D-023).

Time: "edge t" is the clock edge at the end of clock t; a pad output changed at edge t
is visible from clock t+1. The TX cursor is kept in 1/256-clock units so fractional
bit periods never drift (§7.3). Rule numbers refer to ARCHITECTURE.md §14.
"""

from dataclasses import dataclass
from typing import Optional

from . import isa

import tripwire_spec as _S

CMD_LEVEL, CMD_OE, CMD_CLK, CMD_GAP, CMD_SYNC, CMD_SETN, CMD_WAIT, CMD_SAMPLE = (
    _S.PIN_CMD[n] for n in ("LEVEL", "OE", "CLK", "GAP", "SYNC", "SETN", "WAIT", "SAMPLE"))
_BITSYNC_CMDS = {n: _S.PIN_CMD[n] for n in ("FRAME", "LINE", "SYNC", "SETN", "WAIT", "JAM")}


@dataclass
class PinConfig:
    pin_a: Optional[int] = None     # pad index (chip.PAD_*), drive and/or sample
    pin_b: Optional[int] = None     # link / condition input
    # select/frame input (D-014): while pin C != c_active, RX framing is held in reset;
    # deselecting aborts a linked TX shift; with c_oe, pin A is driven only while selected
    pin_c: Optional[int] = None
    pin_s: Optional[int] = None     # sense pad: read instead of pin A (split TXD/RXD transceivers)
    pin_n: Optional[int] = None     # complement output of pin A (differential pairs); SE0 drives it low
    c_active: int = 0
    c_oe: bool = False
    ev_pin: str = "a"               # event generator source: a | c
    txmode: str = "level"           # level | shift | clkgen | pulse | bitsync
    rxmode: str = "off"             # off | shift_rx | linked_rx | bitsync
    # event generator (D-013): EVENT {data[15] = new level of A, data[14:0] = time} on
    # ev_edge of pin A, optionally only while pin B is at level ev_qual (stable for 2 samples)
    ev_edge: Optional[str] = None   # None | rise | fall | both
    ev_qual: Optional[int] = None   # None | 0 | 1
    ev_reset: bool = False          # an event restarts RX word framing
    period: float = 1.0             # bit period in clocks (16.8 fixed point in hardware)
    presc: int = 1                  # clocks per tick for LEVEL/OE/GAP delays (1..256)
    nbits: int = 8                  # TX shift length (SETN changes it)
    rx_nbits: Optional[int] = None  # RX shift length; None = same as nbits (ISA.md §9 question)
    rx_nbits2: int = 0              # two-phase framing: words alternate rx_nbits, rx_nbits2 (0 = off)
    rx_echo: bool = True            # False: drop RX words sampled while this unit's TX was shifting
    order: str = "lsb"              # lsb | msb
    od: bool = False                # open drain: 1 releases (OE=0), 0 drives low
    idle: int = 1
    sampleofs: float = 0.5          # SHIFT_RX: first sample, fraction of a period after the start edge
    autorearm: bool = True
    rx_edge: str = "rise"           # LINKED_RX sampling edge of pin B
    tx_edge: Optional[str] = None   # linked TX shift: change pin A on this edge of pin B
    tx_preload: bool = False        # linked TX: put out bit 0 at once, the rest on TX_EDGE (SPI CPHA=0)
    tx_lentok: bool = False         # DATA carries its length: data[15:12] = nbits-1, payload data[11:0]
    stretch: bool = False           # CLKGEN: wait for pin A to read high before timing the high phase
    # PULSE mode (D-019): each bit b is a two-phase symbol: level symB_first for symB_t1
    # ticks, then the opposite level for symB_t2 ticks (ticks = PRESC clocks). Pulse-width
    # (WS2812, DShot), pulse-distance (IR NEC) and Manchester codes are all this shape.
    sym0_first: int = 1
    sym0_t1: int = 1
    sym0_t2: int = 1
    sym1_first: int = 1
    sym1_t1: int = 1
    sym1_t2: int = 1
    # carrier (D-024): while pin A is at its active (non-IDLE) level it toggles with this period
    # in clocks, 50 % duty, restarting with every mark (IR LEDs, on-off-keyed RF). 0 = off
    carrier: float = 0.0
    # BITSYNC (D-023): shared recovered bit clock, line coding, readback (see bitsync.py)
    sjw: float = 0.0                # max resync step in clocks (0 = hard sync only)
    resync: str = "dom"             # dom: recessive-to-dominant edges only | both
    idle_bits: int = 1              # recessive samples that make the bus idle
    stuff_n: int = 0                # after n equal bits the next is a complement (0 = off)
    stuff_lvl: Optional[int] = None # None: runs of either level | 0 | 1
    crc_width: int = 0              # 0 = no CRC; else 1..16
    crc_poly: int = 0
    crc_init: int = 0
    crc_res: int = 0                # expected CRC register after the whole frame
    crc_xor: int = 0                # XOR-ed into the CRC when it is appended to TX
    delim: Optional[str] = None     # None | flag (stuffing violations, HDLC) | se0 (pins S and B low)
    nrzi: bool = False              # BITSYNC line coding: a 0 is a transition, a 1 is none (D-027)
    oe_auto: bool = False           # BITSYNC half duplex: drive only while transmitting
    crc_skip: int = 0               # BITSYNC RX: the CRC starts after this many frame bits

    @property
    def period_q8(self):
        q = round(self.period * 256)
        if not 256 <= q < (1 << 24):
            raise ValueError("period must be in [1, 65536) clocks")
        return q


FENCE_UNIT = 1                      # the unit with the answer fence (§14 P46); RX_EVENT_FENCE_UNIT in trw_chip.v


class PinUnit:
    def __init__(self, idx, tx_port, rx_prod):
        self.idx = idx
        self.tx_port = tx_port
        self.rx_prod = rx_prod
        self.cfg = PinConfig()
        self.t_cfg = 0
        self.inactive = False
        self.reset_state()
        self.flags = {"LATE": 0, "OVERRUN": 0}
        self.stats = {"tx_tokens": 0, "rx_tokens": 0, "overruns": 0, "bad_tokens": 0}

    def configure(self, now=0, validate=True, **kw):
        self.cfg = PinConfig(**kw)
        c = self.cfg
        if validate:
            for b in (0, 1):
                t1, t2 = getattr(c, f"sym{b}_t1"), getattr(c, f"sym{b}_t2")
                if not (0 <= t1 < 4096 and 0 <= t2 < 4096 and t1 + t2 > 0):
                    raise ValueError(f"sym{b}: durations must be 12-bit ticks, not both zero")
            if (c.txmode == "bitsync") != (c.rxmode == "bitsync"):
                raise ValueError("bitsync: txmode and rxmode must both be bitsync")
            if not 0 <= c.crc_width <= 16:
                raise ValueError("crc_width must be 0..16")
            if c.txmode == "clkgen" and c.period < 2:      # §14 P34 (D-041)
                raise ValueError("clkgen needs period >= 2 clocks")
            if not (c.rx_nbits is None or 1 <= c.rx_nbits <= 16) or not 0 <= c.rx_nbits2 <= 16:
                raise ValueError("rx_nbits must be 1..16 (or unset), rx_nbits2 0..16")   # §14 P41
        self.t_cfg = now
        self.reset_state()
        self.flags["LATE"] = 0
        self.flags["OVERRUN"] = 0

    def reset_state(self):
        c = getattr(self, "cfg", PinConfig())
        self.level = c.idle             # TX output register
        self.oe = int(not (c.txmode == "bitsync" and c.oe_auto))    # OE_AUTO: released until we send
        self.cursor_q8 = 0
        self.tx_nbits = c.nbits
        self.actions = []               # timed: pending (edge, kind, value), sorted by edge
        self.linked_bits = []           # linked: bits still to put out, one per tx_edge
        self.linked_end = False         # linked: return to IDLE on the next tx_edge
        self.clk = None                 # CLKGEN burst state
        self.wait_edge = None           # WAIT: edge of pin B the command stream waits for
        self.driving = False            # a shifted bit is on pin A (echo suppression, §14 P13)
        self._tx_apply = []
        self._rx = "wait_idle"
        self._rx_t0_q8 = 0
        self._rx_n = 0                  # samples since the start edge
        self._rx_bits = []
        self._rx_phase = 0
        self._rx_taint = False
        self._rx_len = None             # SETN rx: RX word length set at run time (None = config)
        self._prev_a = None
        self._prev_b = None
        self._prev_c = None
        self._prev_b_tx = None
        self._sel = True                # registered "selected" (pin C), used for OE gating
        self._sel_next = True
        self._deselect = False          # pin C went inactive this clock
        self._loaded = False            # the RX producer was loaded this clock (§14 P19)
        self._framed = False            # a bit entered RX framing this clock (§14 P38)
        self._preload_clk = None        # clock a linked DATA was preloaded (§14 P36)
        self._car_n = 0                 # clocks since pin A became active (carrier phase)
        self._fenced = self._fence = False    # answer fence (§14 P46): closed before this clock; closed in this clock
        self._event_out = False         # the event that closed it has been loaded
        self._event_now = False         # an event in this clock
        self._loaded_tag = None
        self.bs = None
        if c.txmode == "bitsync":
            from .bitsync import BitSync
            self.bs = BitSync(self)

    # -------------------------------------------------------------- pads
    def pad_drive(self, od=None):
        """(value, oe) this unit drives on pin A, from the registered output."""
        c = self.cfg
        od = c.od if od is None else od
        if c.c_oe and not self._sel:              # §14 P15: C_OE gates every TX mode (BUGS #37)
            return self.level, 0
        v = self.level
        if c.carrier and self.level != c.idle:
            p = round(c.carrier * 256)
            if p >= 2 * 256:
                # P30: toggle k occurs at floor(k * CARRIER / 2) clocks. Count
                # all boundaries reached by this elapsed integer clock; this keeps
                # fractional periods on the specified phase schedule.
                toggles = (((self._car_n + 1) * 512) - 1) // p
                v = self.level if toggles % 2 == 0 else c.idle
        if od:
            return 0, int(v == 0 and self.oe)
        return v, self.oe

    def pad_drive_n(self):
        """(value, oe) on pin N: the complement of pin A before open drain, or low during
        SE0 (§14 P31)."""
        v, e = self.pad_drive(od=False)
        if self.bs is not None and self.bs.se0:
            return 0, e
        return 1 - v, e

    @staticmethod
    def _edge(prev, cur, kind):
        if prev is None or cur is None or prev == cur:
            return False
        return kind == "both" or ((cur == 1) if kind == "rise" else (cur == 0))

    def _event(self, now, a, b, sel_pin):
        """Emit P8 events before mode-specific RX output for same-clock priority."""
        c = self.cfg
        src, prev_src = (a, self._prev_a) if c.ev_pin == "a" else (sel_pin, self._prev_c)
        event = (c.ev_edge is not None and src is not None
                 and self._edge(prev_src, src, c.ev_edge)
                 and (c.ev_qual is None or (b == c.ev_qual and self._prev_b == c.ev_qual)))
        if event:
            # P8: EVENT has priority over another RX producer load this clock.
            self._emit(isa.TAG_EVENT, (src << 15) | (((now - self.t_cfg) // c.presc) & 0x7FFF))
            if c.ev_reset:
                if self.bs is None:
                    self._rx_bits, self._rx_phase, self._rx_taint = [], 0, False
                else:
                    self.bs.bits = []
        self._event_now = event
        self._fence = self._has_fence() and (event or self._fenced)
        return event

    def _has_fence(self):
        """§14 P46: the answer fence of U1, for I2C targets."""
        c = self.cfg
        return (self.idx == FENCE_UNIT and not self.inactive and self._linked() and c.rxmode == "linked_rx" and c.ev_reset
                and c.ev_qual is not None)

    def stop(self):
        """The unit becomes inactive (§14 H2a): it takes no token and loads none. What it has taken goes on."""
        self.inactive = True
        self._fenced = self._fence = self._event_out = False

    def start(self):
        """The first RUN or STEP (§14 H1a)."""
        self.inactive = False

    def _commit_fence(self):
        if not self._has_fence():
            self._fenced = self._event_out = False
        elif self._event_now:
            self._fenced, self._event_out = True, self._loaded
        elif self._fenced and self._event_out and self._loaded and self._loaded_tag == isa.TAG_DATA:
            self._fenced = self._event_out = False

    # ---------------------------------------------------------------- TX
    def _linked(self):
        return self.cfg.txmode == "shift" and self.cfg.tx_edge is not None

    def _tx_ready(self, now):
        if self.wait_edge is not None or self.clk is not None:
            return False                      # WAIT pending, or a CLK burst running
        timed_done = all(t <= now + 1 for t, _, _ in self.actions)
        if self._linked():
            return timed_done and not self.linked_bits   # a pending return-to-idle may be replaced
        return timed_done

    def compute_tx(self, now, b=None, a=None):
        """b: synchronised pin B (linked shifts, WAIT); a: synchronised pin A (CLKGEN STRETCH)."""
        c = self.cfg
        if self.bs is not None:
            self.bs.accept(now, None if self.inactive else self.tx_port, _BITSYNC_CMDS)
            return
        apply = self._tx_apply = []
        shifting = self._linked() and (self.linked_bits or any(kind == "sbit" for _, kind, _ in self.actions))
        if (self._deselect or self._fence) and (self.linked_bits or self.linked_end):
            # §14 P15, P46: deselect aborts a linked shift in progress; pin A returns to IDLE
            self.linked_bits, self.linked_end = [], False
            self.actions = [x for x in self.actions if x[1] != "sbit"]     # a preload not yet on the pin
            apply.append((now, "send", c.idle))
        if self.wait_edge is not None and self._edge(self._prev_b_tx, b, self.wait_edge):
            # §14 P16: WAIT satisfied; the unit's timeline restarts at this edge
            self.wait_edge = None
            self.cursor_q8 = (now + 1) << 8
        port = None if self.inactive else self.tx_port
        idle, taken = not self.linked_end, self.stats["tx_tokens"]
        if self._fence and port is not None and port.avail():
            port.take()                       # §14 P46: dropped
        elif port is not None and port.avail():
            tag, data = port.head()
            clk_more = (self.clk is not None and tag == isa.TAG_CTRL and data >> 12 == CMD_CLK
                        and self.clk["n"] - (self.clk["phase"] == "active") + (data & 0xFF) <= 511)       # §14 P34: 9 bits
            if self.clk is not None and not clk_more:
                self._clk_last(now, a)
            if (self._tx_ready(now) and not shifting and self._cursor_fits(now, tag, data)) or clk_more:
                port.take()
                self.stats["tx_tokens"] += 1
                self._accept(now, tag, data)
        due = [x for x in self.actions if x[0] <= now]
        due.sort(key=lambda x: x[1] == "rxlen")   # §14 P18: a bit of this clock comes before the restart
        self.actions = [x for x in self.actions if x[0] > now]
        for _, kind, value in due:
            if kind == "rxlen":                   # after this clock's RX: its sample is dropped
                self._rx_len = value
                self._rx_bits, self._rx_phase, self._rx_taint = [], 0, False
                if c.rxmode == "shift_rx" and self._rx in ("shift", "off"):    # §14 P37: restart; if it waits, it goes on
                    self._rx = "wait_idle"
            elif kind == "sample":
                if a is not None and self._sel_next:   # §14 P15: discarded while deselected
                    if self._framed:                   # §14 P38: one framing bit per clock
                        if not self.inactive:
                            self.flags["OVERRUN"] = 1
                            self.stats["overruns"] += 1
                    else:
                        self._sample(a)
            else:
                apply.append((_, kind, value))
        if self.clk is not None:
            self._clk_step(now, a, apply)
        # a word taken from idle in this clock waits for the next edge; the end of a word joins this one
        started = idle and self.stats["tx_tokens"] > taken
        if (self._linked() and self._sel_next and not started
                and (self._preload_clk is None or now - self._preload_clk > 1)
                and self._edge(self._prev_b_tx, b, c.tx_edge)):
            # §14 P6: a linked shift changes pin A at the edge of the clock that sees pin B's edge,
            # only while selected, and not in the preload clock or the next (§14 P36)
            if self.linked_bits:
                apply.append((now, "sbit", self.linked_bits.pop(0)))    # beats a LEVEL (P44)
                self.linked_end = not self.linked_bits
            elif self.linked_end:
                apply.insert(0, (now, "send", c.idle))                  # a LEVEL beats it (P44)
                self.linked_end = False
        self._prev_b_tx = b

    def _clk_step(self, now, a, apply):
        """CLKGEN (§14 P11): each period is IDLE for PERIOD/2, then ACTIVE for PERIOD/2."""
        # times in 1/512 clock (q9), so each half is exactly PERIOD/2 (§14 P33); a half
        # period in q9 is the period in q8
        c, k, p = self.cfg, self.clk, self.cfg.period_q8
        if k["phase"] == "idle" and (k["t9"] >> 9) <= now:
            apply.append((now, "level", 1 - c.idle))
            k["phase"], k["t9"] = "active", k["t9"] + p
        elif k["phase"] == "active" and (k["t9"] >> 9) <= now:
            apply.append((now, "level", c.idle))
            k["n"] -= 1
            if c.stretch:
                k["phase"] = "release"            # the IDLE half starts when the line gets there
            else:
                self._clk_next(k["t9"])
        elif k["phase"] == "release" and a == c.idle:
            self._clk_next(now << 9)              # STRETCH: another device held the line

    def _clk_last(self, now, a):
        """§14 P3: another token is taken once the last release of the burst falls on an edge up to now + 1."""
        k, p = self.clk, self.cfg.period_q8
        if self.cfg.stretch:
            if k["phase"] == "release" and k["n"] == 0 and a == self.cfg.idle:
                self._clk_next(now << 9)
            return
        starts = k["phase"] == "idle" and (k["t9"] >> 9) <= now     # the last ACTIVE half starts in this clock
        release = k["t9"] + p if starts else k["t9"]
        if k["n"] == 1 and (starts or k["phase"] == "active") and (release >> 9) <= now + 1:
            if starts:
                self._schedule(now, "level", 1 - self.cfg.idle)
            self._schedule(max(now, release >> 9), "level", self.cfg.idle)
            k["n"] = 0
            self._clk_next(release)

    def _clk_next(self, idle_from_q9):
        k = self.clk
        if k["n"] > 0:
            k["phase"], k["t9"] = "idle", idle_from_q9 + self.cfg.period_q8
        else:
            self.cursor_q8 = idle_from_q9 >> 1    # on the 1/256 grid (§14 P33)
            self.clk = None

    # §14 P32: the cursor stays within 32 767 ticks before / 32 768 ticks after the present
    def _cursor_floor(self, now):
        floor = (now - 32767 * self.cfg.presc) << 8
        if self.cursor_q8 < floor:
            self.cursor_q8 = floor

    def _cursor_fits(self, now, tag, data):
        if tag != isa.TAG_CTRL or self.bs is not None:
            return True
        op, arg = data >> 12, data & 0x0FFF
        if op in (CMD_LEVEL, CMD_OE):
            d = arg & 0x7FF
        elif op in (CMD_GAP, CMD_SAMPLE):
            d = arg
        else:
            return True
        c = self.cfg
        cur = max(self.cursor_q8, (now - 32767 * c.presc) << 8)
        return cur + d * c.presc * 256 <= (now + 32768 * c.presc) << 8

    def _accept(self, now, tag, data):
        c = self.cfg
        earliest_q8 = (now + 1) << 8          # §14 P3: accept at clock n, earliest pad edge n+1
        if tag == isa.TAG_CTRL:
            op, arg = data >> 12, data & 0x0FFF
            if op in (CMD_LEVEL, CMD_OE, CMD_GAP, CMD_SAMPLE) or (op == CMD_SETN and arg & 0x20):
                self._cursor_floor(now)                           # §14 P32
            if op in (CMD_LEVEL, CMD_OE):
                delay = arg & 0x7FF
                t_q8 = self.cursor_q8 + delay * c.presc * 256
                if t_q8 < earliest_q8:
                    if delay:
                        self.flags["LATE"] = 1
                    t_q8 = earliest_q8
                self.cursor_q8 = t_q8
                kind = "level" if op == CMD_LEVEL else "oe"
                self._schedule(t_q8 >> 8, kind, (arg >> 11) & 1)
            elif op == CMD_GAP:
                self.cursor_q8 += arg * c.presc * 256
            elif op == CMD_SYNC:
                self.cursor_q8 = earliest_q8
            elif op == CMD_SETN:
                n = arg & 0x1F
                n = n if 1 <= n <= 16 else 16
                if arg & 0x20:                    # §14 P18: RX length + restart, at the cursor
                    t_q8 = max(self.cursor_q8, earliest_q8)
                    self.cursor_q8 = t_q8
                    self._schedule(t_q8 >> 8, "rxlen", n)
                else:
                    self.tx_nbits = n
            elif op == CMD_SAMPLE:                # §14 P19: sample pin A at cursor + delay
                t_q8 = max(self.cursor_q8 + arg * c.presc * 256, earliest_q8)
                self.cursor_q8 = t_q8
                self._schedule(t_q8 >> 8, "sample", 0)
            elif op == CMD_CLK and c.txmode == "clkgen":
                n = arg & 0xFF
                if self.clk is not None:
                    self.clk["n"] += n                # continues the running burst seamlessly
                elif n:
                    start_q8 = max(self.cursor_q8, earliest_q8)
                    self.clk = {"n": n, "phase": "idle", "t9": 2 * start_q8 + c.period_q8}
                    self._schedule(start_q8 >> 8, "level", c.idle)      # the first IDLE half
            elif op == CMD_WAIT:
                self.wait_edge = "rise" if arg & 1 else "fall"
            else:
                self.stats["bad_tokens"] += 1
        elif tag in (isa.TAG_DATA, isa.TAG_EVENT) and c.txmode == "level":
            start_q8 = max(self.cursor_q8, earliest_q8)   # LEVEL mode: drive data[0]
            self.cursor_q8 = start_q8
            self._schedule(start_q8 >> 8, "level", data & 1)
        elif tag == isa.TAG_DATA and c.txmode != "clkgen":      # §14 P34: ignored in CLKGEN
            n = self.tx_nbits
            if c.tx_lentok:                    # D-013: length in the token
                n, data = (data >> 12) + 1, data & 0x0FFF
            bits = [(data >> i) & 1 for i in range(n)] if c.order == "lsb" else \
                   [(data >> (n - 1 - i)) & 1 for i in range(n)]
            if self._linked():
                # CPHA=0: bit 0 goes out at once only if the unit is idle. If the previous
                # shift is still waiting for its final edge, that edge carries bit 0 (§14 P9).
                if c.tx_preload and not self.linked_end:
                    self._schedule(earliest_q8 >> 8, "sbit", bits[0])
                    bits = bits[1:]
                    self._preload_clk = now               # §14 P36: this clock's edge is used
                self.linked_bits = bits
                self.linked_end = not bits
            elif c.txmode == "pulse":           # §14 P17: one two-phase symbol per bit
                t = max(self.cursor_q8, earliest_q8)
                for bit in bits:
                    first = getattr(c, f"sym{bit}_first")
                    self._schedule(t >> 8, "sbit", first)
                    t += max(1, getattr(c, f"sym{bit}_t1") * c.presc) * 256
                    self._schedule(t >> 8, "sbit", 1 - first)
                    t += max(1, getattr(c, f"sym{bit}_t2") * c.presc) * 256
                self._schedule(t >> 8, "send", c.idle)
                self.cursor_q8 = t
            else:  # timed shift
                start_q8 = max(self.cursor_q8, earliest_q8)
                p = c.period_q8
                for i, bit in enumerate(bits):
                    self._schedule((start_q8 + i * p) >> 8, "sbit", bit)
                end_q8 = start_q8 + n * p
                self._schedule(end_q8 >> 8, "send", c.idle)
                self.cursor_q8 = end_q8
        else:
            self.stats["bad_tokens"] += 1

    def _schedule(self, edge, kind, value):
        self.actions.append((edge, kind, value))
        self.actions.sort(key=lambda a: a[0])   # stable: same-edge actions keep command order

    # ---------------------------------------------------------------- RX
    def compute_rx(self, now, a, b=None, sel_pin=None):
        """a, b, sel_pin: synchronised levels of pins A, B, C this clock (None if not attached)."""
        c = self.cfg
        if self.bs is not None:
            self._event(now, a, b, sel_pin)
            self._tx_apply = []
            if a is not None:
                self.bs.step(now, a, b)
            self._prev_a, self._prev_b, self._prev_c = a, b, sel_pin
            return
        sel = True if (c.pin_c is None or sel_pin is None) else sel_pin == c.c_active
        self._deselect = self._sel_next and not sel
        self._sel_next = sel
        if not sel:                                  # §14 P15: framing held in reset
            self._rx_bits, self._rx_phase, self._rx_taint = [], 0, False
            self._rx = "wait_idle"                    # and SHIFT_RX re-arms, also when it had stopped (BUGS #36, #184)
        self._event(now, a, b, sel_pin)
        if a is not None and sel:
            if c.rxmode == "shift_rx":
                self._shift_rx(now, a)
            elif c.rxmode == "linked_rx" and self._edge(self._prev_b, b, c.rx_edge):
                self._sample(a)
        self._prev_a, self._prev_b, self._prev_c = a, b, sel_pin

    def _word_len(self):
        c = self.cfg
        if self._rx_len is not None:
            return self._rx_len
        return c.rx_nbits2 if (self._rx_phase and c.rx_nbits2) else (c.rx_nbits or c.nbits)

    def _sample(self, bit):
        """Add one sampled bit to the current word; emit it when complete (§14 P13)."""
        c = self.cfg
        self._framed = True
        self._rx_taint |= self.driving
        self._rx_bits.append(bit)
        if len(self._rx_bits) < self._word_len():
            return
        bits = self._rx_bits if c.order == "lsb" else self._rx_bits[::-1]
        if self._rx_taint and not c.rx_echo:
            self.stats["echo_dropped"] = self.stats.get("echo_dropped", 0) + 1
        else:
            self._emit(isa.TAG_DATA, sum(b << k for k, b in enumerate(bits)))
        self._rx_bits, self._rx_taint = [], False
        if c.rx_nbits2:
            self._rx_phase ^= 1

    def _shift_rx(self, now, sample):
        c = self.cfg
        if self._rx == "wait_idle":
            if sample == c.idle:
                self._rx = "armed"
        elif self._rx == "armed":
            if sample != c.idle:               # start edge detected this clock
                self._rx = "shift"
                self._rx_t0_q8 = (now << 8) + round(c.sampleofs * c.period_q8)
                self._rx_n = 0                  # bits that SAMPLE took before stay in the word (§14 P13)
        if self._rx == "shift":
            if now == (self._rx_t0_q8 + self._rx_n * c.period_q8) >> 8:      # §14 P5: bits from SAMPLE do not move them
                self._rx_n += 1
                last = len(self._rx_bits) + 1 == self._word_len()
                self._sample(sample)
                if last:
                    self._rx = "wait_idle" if c.autorearm else "off"

    def _emit(self, tag, data):
        # §14 P19: one RX load per clock. Call order gives the priority: EVENT, then the
        # LINKED_RX/SHIFT_RX word (compute_rx), then the SAMPLE word (compute_tx). BUGS #35
        if self.inactive:
            return                              # §14 H1a, H2a
        if self.rx_prod.free() and not self._loaded:
            self.rx_prod.load(tag, data)
            self._loaded, self._loaded_tag = True, tag
            self.stats["rx_tokens"] += 1
        else:                                   # §4.5: pins never wait; keep the old token
            self.flags["OVERRUN"] = 1
            self.stats["overruns"] += 1

    # -------------------------------------------------------------- commit
    def commit(self):
        self._sel = self._sel_next
        self._commit_fence()
        self._loaded = False
        self._framed = False
        self._car_n = self._car_n + 1 if self.level != self.cfg.idle else 0
        for _, kind, value in self._tx_apply:
            if kind == "oe":
                self.oe = value
            else:
                self.level = value
                # §14 P40: a shifted bit taints; the return to IDLE, a LEVEL or an abort ends it
                self.driving = kind == "sbit"
        self._tx_apply = []
