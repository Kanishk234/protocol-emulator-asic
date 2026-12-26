"""Random programs on the RTL and the model, compared after every clock.

test_l2.py runs one small receive program for a long time. This test does the opposite: many short runs of
random programs (random_image.py), with both lanes, routines, the shared SRAM, all nine channels, all four
pin units, random pad levels and random host traffic.

    make -C test_internal/l2 COCOTB_TEST_MODULES=test_random_programs RANDOM_SEED=1 RANDOM_EPISODES=20

Compared: every lane register, flag, state, routine and output register, every producer and consumer, unit
flags and the pads, with the host's MISO and IRQ (host_link.py works out what they must be).
"""

import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from test_l2 import CSN, MISO, MOSI, RTL_DIR, SCK, _bits
from adapter import CandidateMap, model_snapshot, rtl_snapshot
import tripwire_spec as S
from host import HM, frame_read, frame_write, slot_words
from host_link import HostLink
from random_image import Episode, pin_setups, random_token
from tripsim import Chip
from tripsim.lockstep import first_difference

SEED = int(os.environ.get("RANDOM_SEED", "1"))
EPISODES = int(os.environ.get("RANDOM_EPISODES", "4"))
CLOCKS = int(os.environ.get("RANDOM_CLOCKS", "2500"))
TRACE = os.environ.get("RANDOM_TRACE")                 # write all pin levels to this file (planted_faults.py)
PINS = os.environ.get("RANDOM_PINS", "").split()       # use only the pin settings of these programs
HOST_UI = 1 << CSN | 1 << SCK | 1 << MOSI
IRQ = 6
HALF = 4
RPC, RIR, RIR_STATUS = (S.HOST_LANE_WORDS.index(name) for name in ("rpc", "rir", "rir_status"))


def waveform(data):
    """Host pin levels for one SPI transaction, one entry per half period of 4 clocks."""
    levels = [0]
    for byte in data:
        for i in range(7, -1, -1):
            bit = (byte >> i & 1) << MOSI
            levels += [bit, bit | 1 << SCK]
    return levels + [0, 1 << CSN, 1 << CSN]


def load_writes(ep, model_sram, whole_sram):
    """(address, words) for everything but RUN. The SRAM keeps its contents over a reset, so later episodes
    replace only a part of it."""
    for u, regs in enumerate(ep.pin_regs):
        yield HM["pin_cfg"] + S.PIN_CFG_STRIDE * u, regs
    for pad in range(8, 24):
        if pad not in S.HOST_PADS:
            yield HM["owners"] + pad - 8, [ep.owners.get(pad, 7)]
    yield HM["ports"], [int(on) | tap << 1 | sel << 2 | accept << 6
                        for sel, on, tap, accept in (ep.ports[c] for c in S.FABRIC_CONSUMERS)]
    for lane in range(2):
        for i, word in enumerate(ep.slots[lane]):
            yield HM["slots"] | lane << 8 | i << 4, slot_words(word)
        yield HM["slots"] | lane << 8 | 12 << 4, ep.constants[lane]
        yield HM["lanes"] + S.HOST_LANE_STRIDE * lane, ep.registers[lane]
    if whole_sram:
        yield HM["sram"], ep.sram
    else:
        yield HM["sram"], ep.sram[:32]
        start = ep.rng.randrange(32, len(ep.sram) - 96)
        yield HM["sram"] + start, ep.sram[start:start + 96]


def host_traffic(rng):
    """One random host transaction while the lanes run."""
    kind = rng.random()
    if kind < 0.5:
        tag, data = random_token(rng)
        return frame_write(HM["host_in"] + tag, [data])
    if kind < 0.7:
        return frame_read(HM["host_status"], 2)[0]
    if kind < 0.87:                                         # any word of any block, or a few in a row
        name = rng.choice(list(S.HOST_MAP))
        base, words = S.HOST_MAP[name]
        return frame_read(base + rng.randrange(words + 2) & 0xFFFF, rng.choice((1, 1, 2, 4)))[0]
    if kind < 0.9:
        return frame_write(HM["irq_en"], [rng.randrange(1 << 11) & rng.randrange(1 << 11)])
    if kind < 0.95:
        return frame_write(HM["unit_flags"] + rng.randrange(4), [rng.randrange(4)])
    return frame_write(HM["run"], [rng.choice((0, 1, 2, 3, 3, 3))])


def restart_unit(unit, now):
    """The chip stores a settings word, then restarts the unit two clocks after the write strobe. Event times
    and the cursor count from there."""
    unit.t_cfg = now + 2
    unit.cursor_q8 = (now + 2) << 8


def align_start(dut, chip):
    """Two start values that ARCHITECTURE.md leaves open, taken from the RTL when the units go live: the
    level of pin C seen before RUN, and the phase of the free-running bit clock of BITSYNC (it means nothing
    before the first edge on the bus)."""
    for unit in chip.pins:
        selected = chip.synced(unit.cfg.pin_c)
        unit._sel = unit._sel_next = selected is None or selected == unit.cfg.c_active
    engine = chip.pins[0].bs
    if engine is not None:
        rtl = dut.dut.u_chip.g_unit[0].u_unit.g_bs.u_bs
        engine.t = (chip.cycle << 8) + rtl.tb.value.to_unsigned() - engine.P
        engine.sampled, engine.resynced = bool(_bits(rtl.smp_done)), bool(_bits(rtl.rs_done))
        engine.idle_cnt, engine.bus_idle = _bits(rtl.icnt), bool(_bits(rtl.bus_idle))


class Trace:
    """One 6-byte record per clock: flags, ui_in, uio_in, uo_out, driven uio_out, uio_oe. Flags: [0] rst_n, [1] the model
    agreed with these outputs, [2] MISO means something."""

    def __init__(self, dut, path):
        self.dut, self.file, self.flags = dut, open(path, "wb") if path else None, 0
        if path:
            cocotb.start_soon(self.record())

    async def record(self):
        dut, get = self.dut, lambda pins: int(pins.value) if pins.value.is_resolvable else 0
        while True:
            await FallingEdge(dut.clk)
            await ReadOnly()
            oe = get(dut.uio_oe)
            self.file.write(bytes((get(dut.rst_n) | self.flags, get(dut.ui_in), get(dut.uio_in), get(dut.uo_out),
                                   get(dut.uio_out) & oe, oe)))
            self.flags = 0


class EndEpisode(Exception):
    """The chip and the model part here for a known reason, so the rest of this program tells us nothing."""


def watch_for_the_end(chip):
    """Cases that end an episode.

    - BITSYNC data sent on an idle bus without a SYNC first: ARCHITECTURE.md does not define its timing.
      Every program in programs/ sends the SYNC.
    - A linked shift takes a word in the clock pin C is deselected, with the last word still ending (BUGS #165).
    - SETN rx in the middle of a SHIFT_RX word (BUGS #160).
    - Two SAMPLE commands due in the same clock (BUGS #172).
    - SE0 with readback on: P26 does not say if SE0 counts as a bit that we drive. No program does this.
    """
    for unit in chip.pins:
        act = unit.compute_tx

        def compute_with_due(now, b=None, a=None, unit=unit, act=act):
            due = [kind for edge, kind, _ in unit.actions if edge <= now]
            if due.count("sample") > 1 or "rxlen" in due and unit.cfg.rxmode == "shift_rx" and unit._rx == "shift":
                raise EndEpisode
            act(now, b, a)
        unit.compute_tx = compute_with_due
        if unit._linked():
            compute = unit.compute_tx

            def compute_tx(now, b=None, a=None, unit=unit, compute=compute):
                ending, taken = unit._deselect and unit.linked_end, unit.stats["tx_tokens"]
                compute(now, b, a)
                if ending and unit.stats["tx_tokens"] > taken:
                    raise EndEpisode
            unit.compute_tx = compute_tx
    engine = chip.pins[0].bs
    if engine is not None:
        drive, start = engine._drive, engine._start_frame

        def checked_drive(now, level, raw=False):
            if level is not None and not raw and not engine.in_frame:
                raise EndEpisode
            if raw and engine.rb:
                raise EndEpisode
            drive(now, level, raw)

        def checked_start(now_q8):
            if not engine.newframe and not engine.own and any(item[0] == "b" for item in engine.q):
                raise EndEpisode
            start(now_q8)
        engine._drive, engine._start_frame = checked_drive, checked_start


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


def protocol_view(state):
    """The snapshot without uo3 (MISO) and uo6 (IRQ), which HostLink checks, and without two
    values that mean nothing: an empty RIR (rir_status[15] = 0) and the level of a uio pad that is not driven."""
    uo, uio, oe = state["pads"]
    lanes = []
    for lane in state["lanes"]:
        words = list(lane["debug"])
        if not words[RIR_STATUS] >> 15:
            words[RIR] = 0
        lanes.append(tuple(words))
    return {**state, "lanes": lanes, "pads": (uo & ~(1 << MISO | 1 << IRQ), uio & oe, oe)}


class SramReads:
    """The one intended difference between the two debug views.

    The model shows a word from the SRAM in RPC or RIR right after the read clock. On the chip that word is
    still in the SRAM's output register, and the lane can already use it, but RPC and RIR show it one clock
    later. For that clock the RTL must show the old RPC (an entry-table read) or an empty RIR (a fetch or LD).
    """

    def before_step(self, chip):
        self.lane = chip.cycle % 4
        self.reads = chip.sram.reads
        if self.lane < len(chip.lanes):
            lane = chip.lanes[self.lane]
            self.rpc, self.entry = lane.rpc, lane.mem_req is not None and lane.mem_req[0] == "ENTRY"

    def view(self, chip, state):
        if chip.sram.reads == self.reads:
            return state
        lanes = list(state["lanes"])
        words = list(lanes[self.lane]["debug"])
        if self.entry:
            words[RPC] = self.rpc
        else:
            words[RIR] = 0
            words[RIR_STATUS] &= 0x7FFF
        lanes[self.lane] = {**lanes[self.lane], "debug": tuple(words)}
        return {**state, "lanes": tuple(lanes)}


async def run_episode(dut, cmap, ep, sram, first, trace):
    ui, uio = 1 << CSN | ep.rng.randrange(256) & ~HOST_UI, ep.rng.randrange(256)
    dut.ui_in.value, dut.uio_in.value, dut.rst_n.value = ui, uio, 0
    await ClockCycles(dut.clk, 10, rising=False)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5, rising=False)

    chip = Chip(host_fifo_depth=0)            # the RTL has no FIFO: a token leaves when the host reads it
    chip.sram.mem = sram
    for address, words in load_writes(ep, sram, first):
        for level in waveform(frame_write(address, words)):
            dut.ui_in.value = ui & ~HOST_UI | level
            await ClockCycles(dut.clk, HALF, rising=False)
        for i, word in enumerate(words):
            chip.host_write(address + i, word)
    chip.cycle = _bits(dut.dbg_cycle)
    chip.settle_inputs(ui=ui, uio=uio)

    # The clock-by-clock path starts here. A unit's time base restarts when its settings are written, so write
    # one word of each unit again on the way. The pads move only once the units are live: an edge in the
    # clocks around RUN depends on the level before it, which the model does not keep.
    queue = []
    for address, word in [(HM["pin_cfg"] + S.PIN_CFG_STRIDE * u, regs[0]) for u, regs in enumerate(ep.pin_regs)] + \
            [(HM["run"], ep.run)]:
        queue += [level for level in waveform(frame_write(address, [word])) for _ in range(HALF)]
    boot = len(queue)
    pads = [("ui", b) for b in (0, 1, 2, 3, 7)] + [("uio", b) for b in range(8)]
    reads, live, compared, link, view = SramReads(), False, 0, HostLink(), model_snapshot(chip)
    for clock in range(boot + CLOCKS):
        if not queue and ep.rng.random() < 0.02:
            queue = [level for level in waveform(host_traffic(ep.rng)) for _ in range(HALF)]
        host = queue.pop(0) if queue else 1 << CSN
        for i, (group, bit) in enumerate(pads):
            if clock > boot and ep.rng.random() < ep.toggle[i]:
                if group == "ui":
                    ui ^= 1 << bit
                else:
                    uio ^= 1 << bit
        ui = ui & ~HOST_UI | host
        dut.ui_in.value, dut.uio_in.value = ui, uio
        chip.ui_in, chip.uio_in = ui, uio
        await ReadOnly()
        write, take = link.write, link.take
        link.clock((ui >> CSN & 1, ui >> SCK & 1, ui >> MOSI & 1), chip, view)
        if take:
            chip.fabric.ports["HOST_OUT"].take()
        if write and write[0] != HM["run"]:
            chip.host_write(*write)
            if not live and HM["pin_cfg"] <= write[0] < HM["pin_cfg"] + S.PIN_CFG_STRIDE * 4:
                restart_unit(chip.pins[(write[0] - HM["pin_cfg"]) // S.PIN_CFG_STRIDE], chip.cycle)
        await RisingEdge(dut.clk)
        reads.before_step(chip)
        try:
            chip.step()
        except EndEpisode:
            await FallingEdge(dut.clk)
            break
        compared += live
        await ReadOnly()
        if write and write[0] == HM["run"]:
            chip.host_write(*write)
            if not live:
                align_start(dut, chip)
                apply_known_differences(chip)
                watch_for_the_end(chip)
                live = True
        if not live:
            await FallingEdge(dut.clk)
            continue
        view = reads.view(chip, model_snapshot(chip))
        expected = protocol_view(view)
        observed = protocol_view(rtl_snapshot(dut, cmap))
        if expected != observed:
            difference = first_difference(expected, observed)
            raise AssertionError(f"seed {ep.seed}, pins of {ep.pins}, clock {clock}: "
                                 f"(field, model, RTL) = {difference}")
        uo, (miso, known) = _bits(dut.uo_out), link.miso
        if known and uo >> MISO & 1 != miso or uo >> IRQ & 1 != link.irq:
            raise AssertionError(f"seed {ep.seed}, clock {clock}: MISO, IRQ are {uo >> MISO & 1}, {uo >> IRQ & 1}, "
                                 f"must be {miso if known else '-'}, {link.irq}; the host reads up to {link.address:#06x}")
        trace.flags = 2 | known << 2
        await FallingEdge(dut.clk)
    stats = [lane.stats for lane in chip.lanes]
    return {"clocks compared": compared, "words read by the host": link.reads, "ended early": int(compared < CLOCKS),
            "slots fired": sum(sum(s["fired"]) for s in stats),
            "routine steps": sum(s["routine_steps"] for s in stats),
            "pin tokens in": sum(u.stats["tx_tokens"] for u in chip.pins),
            "pin tokens out": sum(chip.fabric.producers[f"U{u}.rx"].loads for u in range(4))}


@cocotb.test()
async def random_programs(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    cmap, setups, sram, total, bad = CandidateMap(RTL_DIR), pin_setups(), [0] * 512, {}, []
    setups = {name: setups[name] for name in PINS or setups}
    trace = Trace(dut, TRACE)
    await FallingEdge(dut.clk)
    for n in range(EPISODES):
        ep = Episode(SEED * 1000 + n, setups)
        try:
            stats = await run_episode(dut, cmap, ep, sram, n == 0 or bool(bad), trace)
        except AssertionError as error:
            dut._log.error("%s", error)
            bad.append(ep.seed)
            await FallingEdge(dut.clk)
            continue
        for key, value in stats.items():
            total[key] = total.get(key, 0) + value
    if trace.file:
        trace.file.flush()
    dut._log.info("random lockstep: %d of %d programs agree; %s", EPISODES - len(bad), EPISODES,
                  ", ".join(f"{v} {k}" for k, v in total.items()))
    assert not bad, f"different seeds: {bad}"
