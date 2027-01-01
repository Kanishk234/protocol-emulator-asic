"""TRIPWIRE host library: §9 transactions, the D-046 register map, and image loading (§14 H1).

Addresses and layouts come from tools/tripwire_spec.py (generated from spec/tripwire.yaml `host_map`).
"""

import warnings

import tripwire_spec as S

HM = {name: addr for name, (addr, _) in S.HOST_MAP.items()}
LW = {w: j for j, w in enumerate(S.HOST_LANE_WORDS)}
UNITS = len(S.PIN_UNIT_FEATURES)
LANES = S.HOST_MAP["lanes"][1] // S.HOST_LANE_STRIDE
PC_WORDS = max((bit + width - 1) // 16 for bit, width, _ in S.PIN_CFG_FIELDS.values()) + 1
HOST_PADS = set(S.HOST_PADS)
WRITE = 0x80

CHIP_VERSION_V1_1 = "v1.1.0"
CHIP_VERSION_V1_2 = "v1.2"
CHIP_VERSION_UNKNOWN = "not known yet"
_VER_MAJOR, _VER_MINOR = (int(p) for p in S.VERSION.split(".")[:2])
EXPECTED_IDENT = [(_VER_MAJOR << 8) | _VER_MINOR, S.HOST_ID]
_RUN_LIVE_MASK = 1 << S.HOST_RUN_LIVE_BIT
_RUN_LANES_MASK = (1 << LANES) - 1
_RUN_RESERVED_MASK = 0xFFFF & ~(_RUN_LIVE_MASK | _RUN_LANES_MASK)


# ----------------------------------------------------------------------------- transactions (§9)
def frame_write(addr, words):
    """Bytes of a write transaction: CMD (bit 7 = 1), ADDR[15:0], 16-bit words MSB first."""
    out = [WRITE, addr >> 8 & 0xFF, addr & 0xFF]
    for w in words:
        out += [w >> 8 & 0xFF, w & 0xFF]
    return bytes(out)


def frame_read(addr, n):
    """(bytes to send, parse): a read of n words; the reply has one dummy byte after the address."""
    out = bytes([0x00, addr >> 8 & 0xFF, addr & 0xFF] + [0] * (1 + 2 * n))

    def parse(reply):
        data = reply[4:]
        return [data[2 * i] << 8 | data[2 * i + 1] for i in range(n)]
    return out, parse


# ----------------------------------------------------------------------------- encodings
def slot_words(word):
    """A 53-bit slot as its 4 host words (ISA.md §4.1): w0 = [15:0], w1 = [31:16], w2 = [47:32], w3 = [52:48]."""
    return [word & 0xFFFF, word >> 16 & 0xFFFF, word >> 32 & 0xFFFF, word >> 48 & 0x1F]


def port_word(port, producer, mode="blocking", accept=0xF, enable=True):
    """A fabric port register (D-044): [0] en, [1] tap, [5:2] sel, [9:6] accept."""
    sel = S.LEGAL_SOURCES[port].index(producer)
    return int(enable) | int(mode == "tap") << 1 | sel << 2 | (accept & 0xF) << 6


def slot_addr(lane, slot, word):
    return HM["slots"] | lane << 8 | slot << 4 | word


def lane_addr(lane, name):
    return HM["lanes"] + S.HOST_LANE_STRIDE * lane + LW[name]


def load_sequence(image, run=True):
    """Every host write that loads a tripc image, in §14 H1 order, as [(address, [words]), ...]:
    halt, every pin unit's block, owners, the first setting of every unit once more, every fabric port (unused
    ones disabled), each used lane's 12 slots (unused with V = 0) and K, its r0-r3 and STATE, the SRAM, then RUN
    for the used lanes. The owners bring the output pads to their idle levels. A receiver that already listens to
    one of them counts that as a bit, and the second write of its settings restarts it (BUGS #207).
    The pin units work only after a RUN (§14 H1a), so a program without lanes runs an empty lane 0 (BUGS #208).

    The sequence starts from a reset chip, or one after `clear_sequence` (BUGS #157)."""
    seq = [(HM["run"], [0])]
    for u in range(UNITS):
        regs = [int(w, 16) for w in image["pin_regs"][f"U{u}"]]
        seq.append((HM["pin_cfg"] + S.PIN_CFG_STRIDE * u, regs[:PC_WORDS]))
    owners = {pad: 7 for pad in range(8, 24) if pad not in HOST_PADS}
    for pad, unit in image["own"]:
        owners[pad] = unit
    for pad, unit in sorted(owners.items()):
        seq.append((HM["owners"] + pad - 8, [unit]))
    seq += [(addr, words[:1]) for addr, words in seq[1:1 + UNITS]]
    ports = {c: 0 for c in S.FABRIC_CONSUMERS}
    for port, producer, mode, accept in image["connect"]:
        ports[port] = port_word(port, producer, mode, accept)
    seq.append((HM["ports"], [ports[c] for c in S.FABRIC_CONSUMERS]))
    lanes = image["lanes"] or {"L0": {"slots": [], "k": [0] * 4, "regs": [0] * 4}}
    used = sorted(int(name[1:]) for name in lanes)
    for k in used:
        lane = lanes[f"L{k}"]
        words = [int(w, 16) for w in lane["slots"]] + [0] * (12 - len(lane["slots"]))
        for s, w in enumerate(words):               # slots are 16 addresses apart: one transaction each
            seq.append((slot_addr(k, s, 0), slot_words(w)))
        seq.append((slot_addr(k, 12, 0), list(lane["k"])))
        seq.append((lane_addr(k, "r0"), list(lane["regs"]) + [0]))       # r0-r3, then STATE 0
    if image["routines"]:
        seq.append((HM["sram"], list(image["sram"])))
    if run:
        seq.append((HM["run"], [sum(1 << k for k in used)]))
    return seq


def clear_sequence():
    """Host writes that bring a chip that has run back to where a load can start (§14 H2a): halt the lanes and make
    the pin units inactive, release all pads, clear both lanes, the DROPPED counts and the IRQ enables. The pads come
    before the new settings: a unit that already listens to an output pad must not see the old program leave (BUGS #203).
    v1.1.0 does not have this."""
    return [(HM["run"], [1 << S.HOST_RUN_LIVE_BIT]), (HM["owners"], [7] * 16)] + \
        [(lane_addr(k, "flags"), [0]) for k in range(LANES)] + \
        [(HM["dropped"], [0] * len(S.FABRIC_CONSUMERS)), (HM["irq_en"], [0])]


# ----------------------------------------------------------------------------- client
class Host:
    """The host API over a full-duplex SPI transfer function `xfer(bytes) -> bytes` (one CS_n-low
    transaction per call)."""

    def __init__(self, xfer):
        self.xfer = xfer
        self.detected_chip_version = None

    def write(self, addr, words):
        self.xfer(frame_write(addr, list(words)))

    def read(self, addr, n=1):
        out, parse = frame_read(addr, n)
        return parse(self.xfer(out))

    def ident(self):
        return self.read(HM["version"], 2)                     # [version, id]

    def run(self, lanes_mask):
        self.write(HM["run"], [lanes_mask])

    def halt(self):
        self.write(HM["run"], [0])

    def step(self, lanes_mask):
        self.write(HM["step"], [lanes_mask])

    def time(self):
        return self.read(HM["time"])[0]

    def lane(self, k):
        """Lane k's debug block (§9) as {word name: value}."""
        return dict(zip(S.HOST_LANE_WORDS, self.read(HM["lanes"] + S.HOST_LANE_STRIDE * k,
                                                     len(S.HOST_LANE_WORDS))))

    def unit_flags(self):
        return self.read(HM["unit_flags"], UNITS)

    def clear_unit_flags(self, u, overrun=True, late=True):
        self.write(HM["unit_flags"] + u, [int(overrun) | int(late) << 1])

    def push(self, data, tag=S.TAGS["DATA"]):
        """HOST_IN push; returns False (nothing written) while HOST_IN is not free."""
        if not self.read(HM["host_status"])[0] >> 14 & 1:
            return False
        self.write(HM["host_in"] + tag, [data])
        return True

    def push_wait(self, data, tag=S.TAGS["DATA"], *, max_polls):
        """Try one HOST_IN word with a bounded number of status polls.

        False means no write was attempted; retain the word and retry later.
        True means one write was issued, not that a consumer took the token.
        If its consumer is blocked on HOST_OUT, drain HOST_OUT before retry.
        Requires serialized HOST_IN access and no concurrent reset or
        reconfiguration. The poll bound is not a wall-clock timeout.
        Transport errors propagate: do not automatically
        replay a write with unknown completion.
        """
        if type(max_polls) is not int or max_polls < 1:
            raise ValueError("max_polls must be a positive integer")
        for _ in range(max_polls):
            if self.push(data, tag):
                return True
        return False

    def pop(self):
        """HOST_OUT: (tag, data), or None when it holds no token."""
        status = self.read(HM["host_status"])[0]
        if not status >> 15 & 1:
            return None
        return status & 3, self.read(HM["host_out"])[0]

    def pop_burst(self):
        """HOST_OUT: (tag, data), or None, using one contiguous SPI read.

        The chip retains a token that arrives between an empty status sample and
        the data word, so it remains visible to the next poll (BUGS #48).
        Requires the D-046/BUGS #48 behavior; legacy users keep pop().
        Call continuously during a receive burst if the workload needs bounded
        service; one transaction takes at most one token.
        """
        status, data = self.read(HM["host_status"], 2)
        return (status & 3, data) if status >> 15 & 1 else None

    def reset_detection(self):
        """Clear cached chip revision (call after hardware reset, disconnect, or bitstream swap)."""
        self.detected_chip_version = None

    def _read_run_checked(self):
        word = self.read(HM["run"])[0]
        return word, (word & _RUN_RESERVED_MASK) == 0

    def _record_observation(self, observed, *, run_before=None, run_after=None, ident=None):
        prev = self.detected_chip_version
        if prev is not None and prev != observed:
            warnings.warn(
                f"chip revision contradiction: previously {prev}, now observed {observed} "
                f"(ident={[hex(x) for x in ident] if ident is not None else 'unchecked'}, "
                f"run_before={hex(run_before) if run_before is not None else 'n/a'}, "
                f"run_after={hex(run_after) if run_after is not None else 'n/a'}); "
                f"clearing cache (reset or bitstream swap?)",
                RuntimeWarning,
                stacklevel=3,
            )
            self.detected_chip_version = None
            return CHIP_VERSION_UNKNOWN
        self.detected_chip_version = observed
        return observed

    def _check_expected(self, result, expected_version, strict):
        if expected_version is None:
            return result
        if result == CHIP_VERSION_UNKNOWN:
            warnings.warn(
                f"declared chip version {expected_version} could not be verified "
                f"(hardware returned '{CHIP_VERSION_UNKNOWN}')",
                RuntimeWarning,
                stacklevel=3,
            )
            return result
        if result != expected_version:
            msg = f"chip version mismatch: declared {expected_version}, detected {result}"
            if strict:
                raise RuntimeError(msg)
            warnings.warn(msg, RuntimeWarning, stacklevel=3)
        return result

    def detect_chip_version(self, *, allow_clear=False, expected_version=None, strict=False):
        """Identify v1.1.0 vs v1.2 via RUN[15] W1C behavior (Issue #54, §14 H2a).

        Returns 'v1.1.0', 'v1.2', or 'not known yet'.
        - Never guesses before a lane has run (live == 0 returns cached value or 'not known yet').
        - Never halts an actively running lane (run != 0 returns cached value or 'not known yet').
        - Rejects dead/floating/corrupt SPI reads via ident() == [0x0102, 0x7157],
          RUN reserved-bit mask 0x7FFC == 0, double-read stability, and trailing ident().
        - Only writes RUN = 0x8000 (which clears live on v1.2) when allow_clear=True.
        - expected_version: warns via RuntimeWarning on mismatch (or if unverified);
          strict=True raises RuntimeError only on a confirmed version mismatch.
        """
        if expected_version is not None and expected_version not in (CHIP_VERSION_V1_1, CHIP_VERSION_V1_2):
            raise ValueError(f"expected_version must be '{CHIP_VERSION_V1_1}', '{CHIP_VERSION_V1_2}', or None")
        ident_before = self.ident()
        if ident_before != EXPECTED_IDENT:
            self.detected_chip_version = None
            warnings.warn(
                f"unexpected chip ident {[hex(x) for x in ident_before]} "
                f"(expected {[hex(x) for x in EXPECTED_IDENT]}); returning '{CHIP_VERSION_UNKNOWN}'",
                RuntimeWarning,
                stacklevel=2,
            )
            return self._check_expected(CHIP_VERSION_UNKNOWN, expected_version, strict)

        run_before, ok_before = self._read_run_checked()
        if not ok_before:
            self.detected_chip_version = None
            warnings.warn(
                f"invalid RUN register {hex(run_before)} (reserved bits set); returning '{CHIP_VERSION_UNKNOWN}'",
                RuntimeWarning,
                stacklevel=2,
            )
            return self._check_expected(CHIP_VERSION_UNKNOWN, expected_version, strict)

        lanes_active = run_before & _RUN_LANES_MASK
        was_live = bool(run_before & _RUN_LIVE_MASK)
        if lanes_active or not was_live or not allow_clear:
            current = self.detected_chip_version or CHIP_VERSION_UNKNOWN
            return self._check_expected(current, expected_version, strict)

        self.write(HM["run"], [_RUN_LIVE_MASK])
        r1, ok1 = self._read_run_checked()
        r2, ok2 = self._read_run_checked()
        ident_after = self.ident()
        if not (ok1 and ok2 and r1 == r2 and ident_after == EXPECTED_IDENT):
            self.detected_chip_version = None
            warnings.warn(
                f"unstable RUN probe (r1={hex(r1)}, r2={hex(r2)}, "
                f"ident_after={[hex(x) for x in ident_after]}); returning '{CHIP_VERSION_UNKNOWN}'",
                RuntimeWarning,
                stacklevel=2,
            )
            return self._check_expected(CHIP_VERSION_UNKNOWN, expected_version, strict)

        if r1 == _RUN_LIVE_MASK:
            observed = CHIP_VERSION_V1_1
        elif r1 == 0:
            observed = CHIP_VERSION_V1_2
        else:
            self.detected_chip_version = None
            warnings.warn(
                f"unexpected post-clear RUN register {hex(r1)}; returning '{CHIP_VERSION_UNKNOWN}'",
                RuntimeWarning,
                stacklevel=2,
            )
            return self._check_expected(CHIP_VERSION_UNKNOWN, expected_version, strict)

        result = self._record_observation(
            observed, run_before=run_before, run_after=r1, ident=ident_after
        )
        return self._check_expected(result, expected_version, strict)

    def started(self):
        """True once a lane has run since the last reset or clear: RUN bit 15."""
        return bool(self.read(HM["run"])[0] >> S.HOST_RUN_LIVE_BIT & 1)

    def load(self, image, run=True):
        """Load an image. The chip is always cleared first: also a load that was broken off, or one without a RUN,
        leaves settings behind, and RUN bit 15 does not show that (BUGS #206).

        A halt freezes a lane where it stands. A routine that was waiting would then carry over into the next
        program (BUGS #157). v1.1.0 cannot be cleared by a register write, and needs a pulse on rst_n.
        """
        pre_run, pre_ok = self._read_run_checked()
        for addr, words in clear_sequence():
            self.write(addr, words)
        post_run, post_ok = self._read_run_checked()
        still_live = bool(post_run & _RUN_LIVE_MASK)
        if not pre_ok or not post_ok:
            self.detected_chip_version = None
        elif pre_run & _RUN_LIVE_MASK:
            if post_run == _RUN_LIVE_MASK:
                self._record_observation(CHIP_VERSION_V1_1, run_before=pre_run, run_after=post_run)
            elif post_run == 0 and [self.read(HM["version"])[0], self.read(HM["version"] + 1)[0]] == EXPECTED_IDENT:
                # Re-check version/id as 1-word reads so a stuck-low 0x0000 MISO drop cannot cache v1.2.
                self._record_observation(CHIP_VERSION_V1_2, run_before=pre_run, run_after=post_run)
        if still_live:
            raise RuntimeError("the chip has run since its last reset: pulse rst_n, then load")
        for addr, words in load_sequence(image, run):
            self.write(addr, words)


class RegisterModel:
    """The write side of the map in software: applies writes and keeps what each register holds, so a
    sequence can be checked without hardware (slots, K, lane registers, ports, owners, pin blocks, SRAM)."""

    def __init__(self):
        self.mem = {}
        self.run = 0
        self.live = False                               # RUN bit 15 (§14 H2a)

    def write(self, addr, words):
        for i, w in enumerate(words):
            a = addr + i
            if a == HM["owners"] + 3 or a == HM["owners"] + 6:
                continue                                # host pads ignore owner writes
            if HM["slots"] <= a < HM["slots"] + 0x400 and (a - HM["slots"]) >> 8 & 3 < LANES \
                    and self.run >> ((a - HM["slots"]) >> 8 & 3) & 1:
                continue                                # a running lane's slots are not written
            self.mem[a] = w
            if a in (HM["run"], HM["step"]):
                lanes = w & (1 << LANES) - 1
                self.live = bool(lanes) or self.live and not (a == HM["run"] and w >> S.HOST_RUN_LIVE_BIT & 1)
                if a == HM["run"]:
                    self.run = lanes
                self.mem[HM["run"]] = self.run | self.live << S.HOST_RUN_LIVE_BIT

    def slot(self, lane, s):
        w = [self.mem.get(slot_addr(lane, s, i), None) for i in range(4)]
        return None if None in w else w[0] | w[1] << 16 | w[2] << 32 | (w[3] & 0x1F) << 48
