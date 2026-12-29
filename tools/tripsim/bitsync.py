"""BITSYNC pin-unit mode (DECISIONS D-023; ARCHITECTURE.md §14 P20-P26).

One bit clock shared by TX and RX, recovered from the line:
- hard sync on the first recessive-to-dominant edge at bus idle (or at our own frame start);
- resync on later edges, limited to SJW clocks, at most once per bit, and not on edges we
  cause while driving the dominant level;
- a sample point at SAMPLEOFS of the bit; bus idle after IDLE_BITS recessive samples.
Line coding between the bit clock and the words:
- bit stuffing (after STUFF_N equal bits the next is the complement; STUFF_LVL limits it to
  runs of one level), removed on RX and inserted on TX;
- a CRC (any polynomial up to 16 bits) over the destuffed RX bits of the frame, appended to
  TX on request and checked against CRC_RES when the frame length (FRAME) is reached;
- readback: compare each bit we drive with the sampled line, abort or report.
Nothing here is specific to one protocol; CAN is one configuration of it.

Time and edges follow pinunit.py: a TX level set in clock t is on the pad from clock t+1. A bit boundary or
a sample point between two clock edges acts in the clock that contains it (section 14, P33 for CLKGEN).
"""

from collections import deque

from . import isa

# TX status EVENTs: data[15] = 1, [14] sampled level, [13:12] kind, [11:1] line bit, [0] = started
# kinds: 0 arbitration lost, 1 our frame started, 2 reported bit, 3 bit error
# (kind 0 with level 1 and bit 0 = 0xC001: a frame refused because TX is off)
EV_ABORT, EV_STARTED, EV_REPORT, EV_BITERR, EV_REFUSED = 0x8000, 0x9001, 0xA000, 0xB000, 0xC001
ERR_CRC, ERR_STUFF, ERR_ABORT = 0, 1, 2      # ERR data[15:12]


class BitSync:
    def __init__(self, unit):
        self.u = unit
        c = unit.cfg
        self.rec = c.idle                       # recessive level
        self.P = c.period_q8
        self.SP = round(c.sampleofs * self.P)
        self.SJW = round(c.sjw * 256)
        self.t = 0                              # start of the current bit (1/256 clock)
        self.sampled = self.resynced = False
        self.idle_cnt = 0
        self.queued = False                     # bits were queued when this clock began
        self.bus_idle = False                   # set by a sample while we drive nothing, cleared by a frame
        self.prev = None
        # RX frame
        self.in_frame = c.delim == "flag"       # it looks for the first flag at once (§14 P27)
        self.bitno = 0                          # line bits sampled since the frame start
        self.rx_on = self.in_frame              # word framing active
        self.frame_bits = 0                     # destuffed bits of the frame so far
        self.frame_n = self.frame_n_next = 0
        self.rx_stuff = False
        self.run_lvl, self.run_n = None, 0
        self.post_check = False
        self.crc = 0
        self.bits = []
        self.rx_len = c.rx_nbits or c.nbits
        # TX
        self.q = deque()                        # ("b", v, in_crc) | ("line", arg) | ("sync",)
        self.tcrc = c.crc_init                  # TX CRC over the data bits we send (D-025)
        self.newframe = False                   # a SYNC is at the head: start a frame at idle
        self.tx_bit = None                      # level we drive in this bit (None: released)
        self.tx_rb = 0                          # readback mode of that bit
        self.rb, self.tx_stuff = 0, False
        self.tx_run_lvl, self.tx_run_n = None, 0
        self.tx_due = False                     # the last bit made the run STUFF_N long, with stuffing on (§14 P25)
        self.discard = False
        self.wait_sp = False
        self.own = False                        # this unit transmits the frame in progress
        # flag-delimited framing (DELIM = flag, D-025): destuffed bits wait in `held` until
        # STUFF_N + 1 newer ones arrived, so a closing flag's own bits never reach the frame
        self.held, self.hunting, self.after6 = [], True, False
        self.jam = None                         # JAM in progress: [level, bits left, samples to wait, own_ok]
        self.jam_armed = None                   # JAM armed for the next error: (level, bits)
        self.tx_off = False                     # listen-only: nothing is driven (JAM [1] / [2])
        # NRZI (D-027): the line level we last drove / last sampled; SE0 on the complement pad
        self.nrzi_tx = self.nrzi_rx = self.rec
        self.tx_line = None                     # line level we drive this bit (None: released)
        self.tx_raw = False                     # it is a JAM, SE0 or J bit: it starts no frame of ours (§14 P21)
        self.se0 = False
        self.sense_b = None
        self.out = deque()                      # tokens for the producer; one may wait for it (§14 P26)
        self.waiting = 0                        # how many of them were there when this clock began

    # ------------------------------------------------------------ helpers
    def _emit(self, tag, data):
        """A token of this clock. A word or a verdict goes before a status EVENT of the same clock (§14 P26)."""
        if self.u.inactive:                     # §14 H2a
            return
        self.out.insert(len(self.out) if self._is_status((tag, data)) else self.waiting, (tag, data))

    @staticmethod
    def _is_status(token):
        return token[0] == isa.TAG_EVENT and token[1] >> 15

    def _stuff_follower(self):
        """Is there a data bit, a CRC bit or SE0 behind a due stuff bit (§14 P25)? A SYNC starts another frame."""
        for item in self.q:
            if item[0] == "sync":
                return False
            if item[0] != "line" or item[1] & 0x10 or item[1] & 8 and self.u.cfg.crc_width:
                return True
        return False

    def _word(self, bits):
        n = len(bits)
        if self.u.cfg.order == "msb":
            return sum(b << (n - 1 - i) for i, b in enumerate(bits))
        return sum(b << i for i, b in enumerate(bits))

    def _drive(self, now, v, raw=False):
        """Drive data bit v (None = release). NRZI turns a 0 into a transition (D-027); raw
        levels (SE0, J, JAM) bypass it. With OE_AUTO the pad is driven only while we transmit."""
        c = self.u.cfg
        if v is None:
            line, self.nrzi_tx, self.se0 = self.rec, self.rec, False
        elif c.nrzi and not raw:
            line = self.nrzi_tx if v == 1 else 1 - self.nrzi_tx
            self.nrzi_tx = line
        else:
            line = v
        self.tx_line = None if v is None else line
        self.tx_raw = raw
        self.u._tx_apply.append((now, "level", line))
        if c.oe_auto:
            self.u._tx_apply.append((now, "oe", 0 if v is None else 1))

    def _start_frame(self, now_q8):
        c = self.u.cfg
        self.t = now_q8
        self.sampled = self.resynced = False
        self.in_frame, self.rx_on = True, True
        self.bus_idle = False
        self.bitno = self.frame_bits = 0
        if self.u.cfg.delim != "flag":          # else the first flag takes it (§14 P27)
            self.frame_n, self.frame_n_next = self.frame_n_next, 0
        self.rx_stuff = c.stuff_n > 0
        self.run_lvl, self.run_n = None, 0
        self.post_check = False
        self.crc = c.crc_init
        self.bits = []
        self.tx_run_lvl, self.tx_run_n, self.tx_due = None, 0, False
        self.held, self.hunting, self.after6 = [], True, False
        self.nrzi_rx = self.rec

    # ------------------------------------------------------------ RX / timing
    def step(self, now, s, b=None):
        """Called once per clock with the synchronised sense level s (and pin B)."""
        c = self.u.cfg
        self.sense_b = b
        self.queued = self._sending()
        now_q8 = now << 8
        if self.bus_idle and not self.in_frame and self.q and self.q[0][0] == "sync":
            self.q.popleft()                    # at bus idle a SYNC does not wait for a boundary (§14 P21)
            self.newframe, self.tcrc = True, c.crc_init
        if (self.newframe and not self.in_frame and self.bus_idle
                and self.sampled and any(k[0] == "b" for k in self.q)):
            # our frame starts at the next bit boundary after bus idle (§14 P21)
            if now >= (self.t + self.P) >> 8:
                self.newframe = False
                self._start_frame(now_q8)
                self.own = True
                self._emit(isa.TAG_EVENT, EV_STARTED)
                self._tx_bit_start(now)
        edge = self.prev is not None and s != self.prev
        if edge and (s != self.rec or c.resync == "both"):
            if (not self.in_frame and self.bus_idle and s != self.rec
                    and self.tx_line is not None and self.tx_line != self.rec and not self.tx_raw):
                self._start_frame(self.t)       # the echo of our own first bit: keep our timing
                self.own = True
            elif not self.in_frame and self.bus_idle and s != self.rec:
                self._start_frame(now_q8)                              # hard sync
                self.own = False
                first = next((k for k in self.q if k[0] == "b"), None)
                if self.newframe and first is not None and first[1] != self.rec:
                    self.newframe = False       # join: our dominant first bit is this bit (P21)
                    self.own = True
                    self._emit(isa.TAG_EVENT, EV_STARTED)
                    self._tx_bit_start(now)
            elif (self.SJW and not self.resynced
                  and not (self.tx_line is not None and s == self.tx_line)):   # not our own edge
                e = now_q8 - self.t
                if e <= self.SP:                                       # late edge: stretch
                    self.t += min(e, self.SJW)
                else:                                                  # early edge: shorten
                    self.t -= min(self.t + self.P - now_q8, self.SJW)
                self.resynced = True
        if now >= (self.t + self.P) >> 8:
            self.t += self.P
            self.sampled = self.resynced = False
            self._tx_bit_start(now)
        if not self.sampled and now >= (self.t + self.SP) >> 8:
            self.sampled = True
            self._sample(s)
            self.wait_sp = False
        self.prev = s
        self._load_waiting()

    def _load_waiting(self):
        if self.u.inactive:                     # §14 H2a: what waits goes on waiting
            return
        prod = self.u.rx_prod
        if self.out and prod.free() and prod._load is None:
            prod.load(*self.out.popleft())
            self.u.stats["rx_tokens"] += 1
            self.waiting = 0
        if len(self.out) > 1:                   # one may wait: the oldest status, or else the oldest word
            self.u.flags["OVERRUN"] = 1
            self.u.stats["overruns"] += len(self.out) - 1
            self.out = deque([next(filter(self._is_status, self.out), self.out[0])])
        self.waiting = len(self.out)

    def _sample(self, s):
        stuff = self._sample_bit(s)
        if self.jam is not None and not stuff and self.jam[2] > 0:
            self.jam[2] -= 1                                     # counts down to its first bit

    def _sample_bit(self, s):
        """Process one sample; True if it was a stuff bit (removed)."""
        c = self.u.cfg
        self.idle_cnt = self.idle_cnt + 1 if s == self.rec else 0
        if self.idle_cnt >= c.idle_bits and self.tx_bit is None and not (c.delim == "se0" and self.in_frame):
            self.bus_idle = True
        if self.tx_bit is not None and self.tx_rb:           # readback (§14 P26)
            pos = s << 14 | (self.bitno & 0x7FF) << 1
            if self.tx_rb == 2:                                  # expect another node to override
                self._emit(isa.TAG_EVENT, EV_REPORT | pos)
                if s == self.tx_bit:
                    self._error()
            elif s != self.tx_bit and self.tx_rb == 1:           # arbitration: stop quietly
                self._emit(isa.TAG_EVENT, EV_ABORT | pos)
                self._abort()
            elif s != self.tx_bit:                               # strict: a bit error
                self._emit(isa.TAG_EVENT, EV_BITERR | pos)
                self._error()
        if not self.in_frame:
            return False
        self.bitno += 1
        if c.delim == "se0" and s == 0 and self.sense_b == 0:        # both lines low: end of packet
            if self.rx_on and not (c.oe_auto and self.own):
                ok = not c.crc_width or self.crc == c.crc_res
                w = self._word(self.bits) & 0xFFF
                self._emit(isa.TAG_EVENT if ok else isa.TAG_ERR, w | self.own << 14 if ok else ERR_CRC << 12 | w)
            self.in_frame = self.rx_on = False
            self.idle_cnt = 0
            return False
        if c.nrzi:                                                   # D-027: no transition = 1
            s, self.nrzi_rx = int(s == self.nrzi_rx), s
        if c.delim == "flag":
            stuff = self._flag_bit(s)
            if self.idle_cnt >= c.idle_bits and self.tx_bit is None:
                self.in_frame = self.rx_on = False
            return stuff
        if self.idle_cnt >= c.idle_bits and self.tx_bit is None and c.delim != "se0":
            # The sample that establishes idle closes the frame before entering
            # word framing, CRC, or the returned DATA stream.
            self.in_frame = self.rx_on = False
            return False
        if self.rx_on or self.post_check:
            if self.rx_stuff and self._stuff_due():
                if s == self.run_lvl:
                    self._emit(isa.TAG_ERR, ERR_STUFF << 12 | (self.bitno & 0x7FF))
                    self.rx_on = self.post_check = False
                    self._error(abort_tx=self.own)
                    return False
                self.run_lvl, self.run_n = s, 1 if c.stuff_lvl in (None, s) else 0
                if self.post_check:
                    self.post_check = self.rx_stuff = False
                return True                                            # stuff bit removed
            if self.post_check:
                self.post_check = self.rx_stuff = False
                return False
            self._run(s)
            self._frame_bit(s)
        if self.idle_cnt >= c.idle_bits and self.tx_bit is None and c.delim != "se0":
            self.in_frame = self.rx_on = False  # (with DELIM = se0 only SE0 ends a frame: NRZI 1s
        return False                            # are runs of the idle level)

    def _flag_bit(self, s):
        """DELIM = flag (§14 P27): STUFF_N ones then a 0 is a stuff bit; a (STUFF_N + 1)th one
        followed by a 0 is a flag, which ends the frame and opens the next; one more one aborts."""
        c = self.u.cfg
        n, lvl = c.stuff_n, c.stuff_lvl if c.stuff_lvl is not None else 1
        if self.after6:
            self.after6 = False
            if s != lvl:                                       # a flag
                self._flag_close()
                self.run_n = 0
            else:                                              # abort (7 ones)
                if self.frame_bits and not self.hunting:          # a frame with data was cut
                    self._emit(isa.TAG_ERR, ERR_ABORT << 12 | (self.bitno & 0x7FF))
                self.hunting, self.held = True, []
                self.run_n = n + 2
            return False
        if s == lvl:
            self.run_n += 1
            if self.run_n == n + 1:
                self.after6 = True
                return False
            if self.run_n > n + 1:
                return False                                   # still in an abort / idle run
        else:
            stuffbit = self.run_n == n
            self.run_n = 0
            if stuffbit:
                return True
        if self.hunting:
            return False
        self.held.append(s)
        if len(self.held) > n + 1:
            self._frame_bit(self.held.pop(0))
        return False

    def _flag_close(self):
        """A flag: the held bits were the flag's own; close the frame (if any), open the next."""
        c = self.u.cfg
        if not self.hunting and (self.frame_bits or self.bits):
            ok = not c.crc_width or self.crc == c.crc_res
            w = self._word(self.bits) & 0xFFF
            self._emit(isa.TAG_EVENT if ok else isa.TAG_ERR, w | self.own << 14 if ok else ERR_CRC << 12 | w)
        self.held, self.bits, self.frame_bits, self.hunting = [], [], 0, False
        self.bitno, self.crc = 0, c.crc_init
        self.frame_n, self.frame_n_next = self.frame_n_next, 0

    def _stuff_due(self):
        return self.run_n >= self.u.cfg.stuff_n

    def _run(self, s):
        lvl = self.u.cfg.stuff_lvl
        if lvl is None:
            self.run_n = self.run_n + 1 if s == self.run_lvl else 1
        else:
            self.run_n = self.run_n + 1 if s == lvl else 0
        self.run_lvl = s

    def _frame_bit(self, s):
        c = self.u.cfg
        self.frame_bits += 1
        if c.oe_auto and self.own:
            return                              # half duplex: our own packet is not reported
        if c.crc_width and self.frame_bits > c.crc_skip:
            msb = (self.crc >> (c.crc_width - 1)) & 1
            self.crc = (self.crc << 1) & ((1 << c.crc_width) - 1)
            if msb ^ s:
                self.crc ^= c.crc_poly
        self.bits.append(s)
        if self.frame_n and self.frame_bits == self.frame_n:          # §14 P24
            ok = not c.crc_width or self.crc == c.crc_res
            w = self._word(self.bits) & 0xFFF
            # the last word: EVENT (data[14] = our own frame) if the CRC is good, else ERR
            self._emit(isa.TAG_EVENT if ok else isa.TAG_ERR, w | self.own << 14 if ok else ERR_CRC << 12 | w)
            self.bits = []
            if c.delim == "flag":               # nothing more until the next flag (§14 P24)
                self.hunting, self.held = True, []
            else:
                self.rx_on, self.post_check = False, self.rx_stuff
        elif len(self.bits) == self.rx_len:
            self._emit(isa.TAG_DATA, self._word(self.bits))
            self.bits = []

    # ------------------------------------------------------------ TX
    def _error(self, abort_tx=True):
        """A detected error (stuff error, bit error, missing override): stop our TX and fire the
        armed JAM, if any, from the next bit (§14 P28)."""
        if abort_tx:
            self._abort()
        if self.jam_armed is not None:
            lvl, n = self.jam_armed
            self.jam_armed = None
            self.jam = [lvl, n, 0, True]

    def _abort(self):
        self.own = False
        self.q.clear()
        self.tx_bit, self.tx_rb = None, 0
        self.rb, self.tx_stuff, self.tx_due = 0, False, False
        self.newframe = False
        self.discard = True

    def _tx_bit_start(self, now):
        c = self.u.cfg
        if self.tx_off:
            self.jam = None
            self.tx_bit, self.tx_rb = None, 0
            self._drive(now, None)
            return
        if self.jam is not None and self.jam[2] == 0:           # JAM (§14 P28)
            lvl, left, _, own_ok = self.jam
            if own_ok or not (self.own and self.in_frame):       # a response never covers our frame
                self.tx_bit, self.tx_rb = lvl, 0
                self._drive(now, lvl, raw=True)                  # a line level, not a data bit for NRZI
                self.nrzi_tx = lvl
                self.jam[1] -= 1
                if self.jam[1] == 0:
                    self.jam = None
                return
            self.jam = None
        # a stuff bit due after the last stuffed bit goes out before any LINE change (§14 P23)
        due = self.tx_due and self._stuff_follower()
        while not due and self.q and self.q[0][0] not in ("b", "x"):
            item = self.q[0]
            self.q.popleft()
            if item[0] == "sync":                                # the next bits wait for bus idle, an SE0 does not (§14 P29)
                self.newframe, self.tcrc, self.tx_due = True, c.crc_init, False
                continue
            arg = item[1]
            self.rb, self.tx_stuff = arg & 3, bool(arg & 4)
            if arg & 0x10:                                       # SE0 for n bits, then J (§14 P29)
                n = ((arg >> 8) & 15) + 1
                for kind in ["j"] + ["se0"] * n:
                    self.q.appendleft(("x", kind))
            if arg & 0x40:
                self.tcrc = c.crc_init
            if arg & 8 and c.crc_width:
                val = self.tcrc ^ c.crc_xor
                for i in reversed(range(c.crc_width)):
                    self.q.appendleft(("b", (val >> (c.crc_width - 1 - i)) & 1, False))
        if self.newframe and not (self.q and self.q[0][0] == "x"):       # an SE0 without bits does not wait (§14 P29)
            self.tx_bit = None                  # waiting for bus idle, or for another node's frame to end
            self._drive(now, None)
            return
        if not due and self.q and self.q[0][0] == "x":          # SE0, then J, then release
            kind = self.q.popleft()[1]
            self.se0 = kind == "se0"
            self.tx_bit, self.tx_rb = (0 if self.se0 else self.rec), 0
            self._drive(now, self.tx_bit, raw=True)
            if not self.se0:
                self.nrzi_tx = self.rec
            return
        if due:
            v = 1 - self.tx_run_lvl                                    # stuff bit
        elif self.q and self.q[0][0] == "b":
            _, v, in_crc = self.q.popleft()
            if in_crc and c.crc_width:
                msb = (self.tcrc >> (c.crc_width - 1)) & 1
                self.tcrc = (self.tcrc << 1) & ((1 << c.crc_width) - 1)
                if msb ^ v:
                    self.tcrc ^= c.crc_poly
        else:
            self.tx_bit, self.tx_rb = None, 0
            self._drive(now, None)
            if self.tx_due:                     # no stuff bit without a follower; the run is over
                self.tx_run_lvl, self.tx_run_n, self.tx_due = None, 0, False
            return
        if c.stuff_lvl is None:                 # runs count every bit sent, stuffed or not, up to 15 (P25)
            self.tx_run_n = min(self.tx_run_n + 1, 15) if v == self.tx_run_lvl else 1
        else:
            self.tx_run_n = min(self.tx_run_n + 1, 15) if v == c.stuff_lvl else 0
        self.tx_run_lvl = v
        self.tx_due = bool(self.tx_stuff and c.stuff_n and self.tx_run_n == c.stuff_n)
        self.tx_bit, self.tx_rb = v, self.rb
        self._drive(now, v)

    def _sending(self):
        """Bits, a CRC or an SE0 are still queued."""
        return any(k[0] in ("b", "x") or k[0] == "line" and (k[1] & 0x10 or k[1] & 8 and self.u.cfg.crc_width)
                   for k in self.q)

    def accept(self, now, port, cmds):
        """TX half: take one token if it may be taken now (§14 P25)."""
        if port is None or not port.avail():
            return
        tag, data = port.head()
        c = self.u.cfg
        op, arg = data >> 12, data & 0xFFF
        rx_cmd = tag == isa.TAG_CTRL and (op in (cmds["FRAME"], cmds["JAM"])
                                          or (op == cmds["SETN"] and arg & 0x20))
        if not rx_cmd:
            if self.wait_sp or self.queued or self._sending():
                return
        port.take()
        self.u.stats["tx_tokens"] += 1
        if rx_cmd:
            if op == cmds["JAM"]:                                   # §14 P28
                lvl, n, d = (arg >> 5) & 1, (arg >> 8) + 1, (arg >> 6) & 3
                if arg & 6:                                         # TX off / on (listen-only)
                    self.tx_off = bool(arg & 2)
                    if self.tx_off:
                        self._abort()
                        self.jam = self.jam_armed = None
                    else:
                        self.discard = False
                elif arg & 0x10:
                    self.jam_armed = (lvl, n) if arg & 1 == 0 else None     # [0] = disarm
                elif arg & 1:
                    pass                                                # [0] alone is ignored
                elif self.own and self.in_frame:
                    pass                                                # response JAM refused now
                else:
                    self.jam = [lvl, n, d + 1, False]
            elif op == cmds["FRAME"]:
                n = arg & 0x7FF
                if arg & 0x800:                 # for the next frame
                    self.frame_n_next = n
                elif self.in_frame and self.rx_on and self.frame_bits < n and not (c.delim == "flag" and self.hunting):
                    self.frame_n = n            # for the frame in progress
                else:
                    self.u.flags["LATE"] = 1    # no frame, or already past n bits
            else:
                n = arg & 0x1F
                self.rx_len = n if 1 <= n <= 16 else 16     # §14 P4 (BUGS #38)
                self.bits = []
            return
        if self.tx_off:                         # listen-only: every TX token is dropped
            if tag == isa.TAG_CTRL and op == cmds["SYNC"]:
                self._emit(isa.TAG_EVENT, EV_REFUSED)
                self._load_waiting()
            return
        if tag == isa.TAG_CTRL and op == cmds["SYNC"]:
            self.discard = False
            self.q.append(("sync",))
        elif tag == isa.TAG_CTRL and op == cmds["WAIT"] and arg & 2:
            self.discard = False                # a WAIT is also a synchronisation point
            self.wait_sp = True
        elif self.discard:
            pass                                # after a readback abort, until SYNC or WAIT
        elif tag == isa.TAG_CTRL and op == cmds["LINE"]:
            self.q.append(("line", arg))
        elif tag == isa.TAG_DATA:
            n = c.nbits
            if c.tx_lentok:
                n, data = (data >> 12) + 1, data & 0x0FFF
            bits = [(data >> i) & 1 for i in range(n)] if c.order == "lsb" else \
                   [(data >> (n - 1 - i)) & 1 for i in range(n)]
            self.q.extend(("b", v, True) for v in bits)
        else:
            self.u.stats["bad_tokens"] += 1
