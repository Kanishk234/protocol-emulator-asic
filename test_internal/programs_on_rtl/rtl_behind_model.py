"""pytest plugin: every program test and rule test of the model also runs on the Verilog.

    scripts/programs_on_rtl.sh

The tests in tools/kernels/tests load a program into the model, play the other side of the wire, and check the result.
Those in tools/tripsim/tests check single rules of ARCHITECTURE.md and ISA.md.
With this plugin each model has the Verilog chip behind it. The chip gets the same program through its host registers,
and then the same pin levels and host words in every clock. It has to show the same pads after every clock, and the same
lane registers, channels and flags after every sixteenth. So a test that passes has passed on the Verilog too.

The SPI link is left out (any_host.v). A model with another size than the chip, or a test that does something the chip
cannot do, is not compared. The report at the end says how many. Known differences are in docs/BUGS.md.
"""
from collections import Counter
import ctypes
import dataclasses
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT/'tools', ROOT/'test_internal/l2'):
    sys.path.insert(0, str(path))
import pytest  # noqa: E402
import tripc  # noqa: E402
import tripwire_spec as S  # noqa: E402
from tripsim import Chip, pinregs  # noqa: E402
from tripsim.isa import encode_slot  # noqa: E402
from tripsim.lane import Lane  # noqa: E402
from tripsim.lockstep import first_difference, snapshot  # noqa: E402
from adapter import CandidateMap, _lane_words  # noqa: E402
from known_differences import apply_known_differences  # noqa: E402

LIB = ctypes.CDLL(os.environ['RTL_LIBRARY'])
LIB.chip_new.restype = ctypes.c_void_p
for name in ('chip_free', 'chip_clock', 'chip_time', 'chip_inputs', 'chip_pads', 'chip_state'):
    getattr(LIB, name).argtypes = [ctypes.c_void_p] + [ctypes.c_int] * {
        'chip_free': 0, 'chip_clock': 6, 'chip_time': 1, 'chip_inputs': 2, 'chip_pads': 0, 'chip_state': 0}[name]
LIB.chip_state.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
LIB.chip_bit_clock.argtypes = LIB.chip_state.argtypes
LIB.chip_bit_clock.restype = LIB.chip_time.restype = LIB.chip_clock.restype = LIB.chip_inputs.restype = LIB.chip_free.restype = None
MAP = CandidateMap(ROOT/'src')
UO = 0xff & ~(1 << 3 | 1 << 6)                                  # without MISO and IRQ
RIR_STATUS, RIR = (S.HOST_LANE_WORDS.index(n) for n in ('rir_status', 'rir'))
CLOCKS, COMPARED, PROGRAMS = Counter(), Counter(), Counter()
SETTLE = 8                                                      # clocks between the last setting and RUN


class Rtl:
    """The Verilog chip that follows one model. It runs one clock behind, because a host word that a test writes between
    two clocks of the model reaches the registers of the chip at the end of a clock."""

    def __init__(self, model):
        self.model, self.chip = model, ctypes.c_void_p(LIB.chip_new())
        self.last = None                                        # inputs of the clock that the chip still has to do
        self.words, self.settled = [], None
        self.start()

    def __del__(self):
        LIB.chip_free(self.chip)

    def clock(self, ui, uio, word=None, take=0, rst_n=1):
        address, value = word or (-1, 0)
        LIB.chip_clock(self.chip, rst_n, ui, uio, address, value, take)

    def start(self):
        m = self.model
        (ui, uio), (ui_before, uio_before) = m._sync
        for _ in range(4):
            self.clock(ui, uio, rst_n=0)
        base = {name: S.HOST_MAP[name][0] for name in S.HOST_MAP}
        words = []
        for u, cfg in enumerate(m.pin_regs):
            words += [(base['pin_cfg'] + u * S.PIN_CFG_STRIDE + i, w) for i, w in enumerate(cfg)]
        words += [(base['owners'] + i, 7 if m.owner[8 + i] is None else m.owner[8 + i]) for i in range(16)]
        words += [(base['ports'] + i, m.host_read(base['ports'] + i)) for i in range(len(m.port_names))]
        for n, lane in enumerate(m.lanes):
            at = base['slots'] + (n << 8)
            for s, slot in enumerate(lane.slots):
                packed = encode_slot(slot)
                words += [(at + (s << 4) + i, packed >> 16 * i & 0xffff) for i in range(4)]
            words += [(at + (12 << 4) + i, lane.k[i]) for i in range(4)]
            at = base['lanes'] + n * S.HOST_LANE_STRIDE
            words += [(at + i, lane.regs[i]) for i in range(4)] + [(at + 4, lane.state)]
        for word in words:
            self.clock(ui, uio, word)
        for i, value in enumerate(m.sram.mem):                  # each word waits for the host's turn at the memory
            self.clock(ui, uio, (base['sram'] + i, value))
            for _ in range(4):
                self.clock(ui, uio)
        # Each configuration word restarts its unit, and the unit measures time from there. On the chip a few clocks pass
        # until RUN, in the model none. So the last word of each unit comes at the end, and the model gets its time.
        restarts = range(len(m.pin_regs))
        for u in restarts:
            self.clock(ui, uio, (base['pin_cfg'] + u * S.PIN_CFG_STRIDE, m.pin_regs[u][0]))
        for _ in range(SETTLE):
            self.clock(ui, uio)
        for u in restarts:
            restart = m.cycle - (SETTLE + len(m.pin_regs) - u) + 1
            m.pins[u].configure(now=restart, validate=False, **dataclasses.asdict(pinregs.decode(m.pin_regs[u], u)))
            m.pins[u].cursor_q8 = restart << 8                  # configure() leaves it at time 0
        run = sum(lane.running << n for n, lane in enumerate(m.lanes))
        if m.live or run:
            self.clock(ui, uio, (base['run'], run))
        LIB.chip_time(self.chip, m.cycle & 0xffff)
        # Start values that ARCHITECTURE.md leaves open, as in test_random_programs.py: the level of pin C before RUN, and
        # the phase of the free-running bit clock of bit-sync mode.
        for unit in m.pins:
            selected = m.synced(unit.cfg.pin_c)
            unit._sel = unit._sel_next = selected is None or selected == unit.cfg.c_active
        engine = m.pins[0].bs
        if engine is not None:
            raw = (ctypes.c_uint32 * 5)()
            LIB.chip_bit_clock(self.chip, raw)
            engine.t = (m.cycle << 8) + raw[0] - engine.P
            engine.sampled, engine.resynced, engine.idle_cnt, engine.bus_idle = bool(raw[1]), bool(raw[2]), raw[3], bool(raw[4])
        apply_known_differences(m)
        LIB.chip_inputs(self.chip, uio << 8 | ui, uio_before << 8 | ui_before)

    def before_step(self):
        """The model is about to do a clock. First the chip does the one before, then both must agree."""
        if self.last:
            ui, uio, word, take = self.last
            words = self.words + ([word] if word else [])
            if len(words) > 1:
                raise Unsupported('two host words in one clock')
            self.clock(ui, uio, words[0] if words else None, take)
            self.words = []
            if self.settled:
                LIB.chip_inputs(self.chip, *self.settled)
                self.settled = None
            self.compare()
        m = self.model
        inlet, outlet = m.fabric.producers['HOST_IN'], m.fabric.ports['HOST_OUT']
        word = None
        if m.host_in and inlet.free() and inlet._load is None:
            tag, data = m.host_in[0]
            word = (S.HOST_MAP['host_in'][0] + tag, data)
        take = outlet.avail() and len(m.host_out) < m.host_fifo_depth
        self.last = m.ui_in, m.uio_in, word, int(bool(take))

    def compare(self):
        m = self.model
        pads = LIB.chip_pads(self.chip)
        uo, uio, oe = m.outputs()
        COMPARED['pads'] += 1
        if (pads & UO, pads >> 8 & pads >> 16 & 0xff, pads >> 16 & 0xff) != (uo & UO, uio & oe, oe):
            raise AssertionError(f'RTL differs from the model in clock {m.cycle}: pads (uo, uio, oe) are '
                                 f'{pads & 0xff:02x} {pads >> 8 & 0xff:02x} {pads >> 16 & 0xff:02x}, '
                                 f'not {uo:02x} {uio:02x} {oe:02x}')
        if m.cycle % 16 == 3:                                   # not in the clocks after a memory read (BUGS #168 ff.)
            COMPARED['state'] += 1
            expected, state = view(snapshot(m)), view(self.state())
            if expected != state:
                difference = first_difference(expected, state)
                raise AssertionError(f'RTL differs from the model in clock {m.cycle}: {difference}')

    def state(self):
        raw = (ctypes.c_uint32 * 64)()
        LIB.chip_state(self.chip, raw)
        words = iter(raw)

        def take(n):
            return sum(next(words) << 32 * i for i in range(n))
        cycle, run, lane, valid, seq, tok, ports, dropped, over, late = map(take, (1, 1, 12, 1, 1, 6, 3, 3, 1, 1))
        return {
            'cycle': cycle, 'run': run & 3 | (run >> 2) << S.HOST_RUN_LIVE_BIT,
            'lanes': tuple({'name': f'L{k}', 'debug': _lane_words(lane >> 180 * k & (1 << 180) - 1)} for k in range(2)),
            'producers': tuple((n, (valid >> i & 1, seq >> i & 1, tok >> 18 * i + 16 & 3, tok >> 18 * i & 0xffff))
                               for i, n in enumerate(MAP.producers)),
            'ports': tuple((n, ports >> 10 * i & 0x3ff, dropped >> 8 * i & 0xff) for i, n in enumerate(MAP.consumers)),
            'unit_flags': tuple(over >> u & 1 | (late >> u & 1) << 1 for u in range(4)), 'pads': ()}


def view(state):
    lanes = []
    for lane in state['lanes']:
        words = list(lane['debug'])
        if not words[RIR_STATUS] >> 15:
            words[RIR] = 0                                      # an empty RIR means nothing
        lanes.append(tuple(words))
    return {**state, 'cycle': state['cycle'] & 0xffff, 'lanes': lanes, 'pads': ()}


class Unsupported(Exception):
    pass


def give_up(chip, reason):
    chip.rtl = None
    COMPARED[f'not compared: {reason}'] += 1


model_step, model_init = Chip.step, Chip.__init__


def full_size(chip, lanes=None, slots=12, pin_units=None, *args, **kwargs):
    """A test may leave out a lane or a pin unit that its program does not use. The chip always has them."""
    model_init(chip, None if lanes == 1 else lanes, slots, None if pin_units and pin_units < 4 else pin_units,
               *args, **kwargs)


def step(chip):
    if 'rtl' not in chip.__dict__:
        chip.rtl = None
        if len(chip.lanes) != 2 or len(chip.pins) != 4 or len(chip.sram.mem) != 512 or len(chip.lanes[0].slots) != 12:
            give_up(chip, 'another size than the chip')
        elif any(lane.fire_period != 1 for lane in chip.lanes):
            give_up(chip, 'slower lanes, a model experiment')
        elif any(lane.stepping for lane in chip.lanes) or (chip.live and not any(lane.running for lane in chip.lanes)):
            give_up(chip, 'starts with STEP, or stopped before the first clock')
        elif any(port.src is not None and port.src.name not in S.LEGAL_SOURCES[port.name]
                 for port in chip.fabric.ports.values()):
            give_up(chip, 'a connection that the chip does not have')
        else:
            chip.rtl = Rtl(chip)
            name = getattr(chip, 'program', None)
            if name:
                PROGRAMS[name] += 1
    if chip.rtl:
        try:
            chip.rtl.before_step()
        except Unsupported as error:
            give_up(chip, str(error))
    model_step(chip)


def host_word(chip, *words):
    """The test changed something between two clocks: the chip gets the same host words."""
    if chip.__dict__.get('rtl'):
        chip.rtl.words += words


def mirror(name, words):
    original = getattr(Chip, name)

    def method(chip, *args, **kwargs):
        result = original(chip, *args, **kwargs)
        if chip.__dict__.get('rtl'):
            host_word(chip, *words(chip, *args, **kwargs))
        return result
    setattr(Chip, name, method)


def run_word(chip, *_, **__):
    return [(S.HOST_MAP['run'][0], sum(lane.running << n for n, lane in enumerate(chip.lanes)))]


def port_word(chip, port, *_, **__):
    at = S.HOST_MAP['ports'][0] + chip.port_names.index(port)
    return [(at, chip.host_read(at))]


def settled(chip, *_, **__):
    (ui, uio), (ui_before, uio_before) = chip._sync
    chip.rtl.settled = uio << 8 | ui, uio_before << 8 | ui_before
    return []


LATE_PULSES = 'BUGS #159: one clock more between two words of pulses'
EXPECTED = {'test_sk6812_rgbw_buffers_both_words_and_resets': LATE_PULSES,
            'test_pulse_width_symbols_exact_and_back_to_back': LATE_PULSES,
            'test_p32_a_very_old_cursor_moves_up_to_a_whole_tick': 'BUGS #189: the chip keeps the clocks inside the tick',
            'test_p34_a_gap_between_two_clk_tokens_counts': 'BUGS #190: the chip joins the two clock bursts'}
MODEL_ONLY = {'test_p44_same_edge_order_in_linked_mode': 'sets the inside of the model by hand'}


def pytest_collection_modifyitems(items):
    for item in items:
        if item.originalname in EXPECTED:
            item.add_marker(pytest.mark.xfail(reason=EXPECTED[item.originalname], strict=True))
        if item.originalname in MODEL_ONLY:
            item.add_marker(pytest.mark.skip(reason=MODEL_ONLY[item.originalname]))


def pytest_configure(config):
    Chip.step, Chip.__init__ = step, full_size
    writes = Chip.host_write

    def host_write(chip, address, value):
        chip.__dict__['inside'] = True                          # run() and halt() below are part of this word
        try:
            result = writes(chip, address, value)
        finally:
            chip.__dict__['inside'] = False
        host_word(chip, (address & 0xffff, value & 0xffff))
        return result
    mirror('run', lambda chip, *a, **k: [] if chip.__dict__.get('inside') else run_word(chip))
    mirror('halt', lambda chip, *a, **k: [] if chip.__dict__.get('inside') else run_word(chip))
    mirror('connect', port_word)
    mirror('own', lambda chip, pad, unit: [(S.HOST_MAP['owners'][0] + pad - 8, 7 if unit is None else unit)])
    mirror('settle_inputs', settled)
    mirror('pin_config', lambda chip, unit, **_: [
        (S.HOST_MAP['pin_cfg'][0] + unit * S.PIN_CFG_STRIDE + i, w) for i, w in enumerate(chip.pin_regs[unit])])
    Chip.host_write = host_write

    compile_file, load = tripc.compile_file, tripc.load

    def named_compile(path, params=None):
        image, notes = compile_file(path, params)
        image['program'] = Path(path).stem
        return image, notes

    def named_load(chip, image, run=True):
        chip.program = image.get('program')
        return load(chip, image, run)
    tripc.compile_file, tripc.load = named_compile, named_load


def pytest_sessionfinish(session):
    folder = os.environ.get('RTL_REPORT')
    if folder and COMPARED:
        (Path(folder)/f'{os.getpid()}.json').write_text(json.dumps(dict(compared=COMPARED, programs=PROGRAMS)))
