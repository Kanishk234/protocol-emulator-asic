"""Protocols picked by public randomness (docs/reports/RANDOM_DRAW.md), on the released Verilog.

The peers and decoders here are written from the protocol descriptions. Where sigrok has a decoder it must agree.
Slow protocols are recorded as level changes, not as one sample per clock.
"""

import pathlib
import random
import re
import zlib

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, First, RisingEdge, Timer, ValueChange
from cocotb.utils import get_sim_time

from chiplib import S, TAGS, load, sigrok, start

DATA, EVENT, ERR = (TAGS[name] for name in ("DATA", "EVENT", "ERR"))
SRAM = S.HOST_MAP["sram"][0]


def now_us():
    return get_sim_time("ns") / 1000


class Edges:
    """The changes of some output pins, as (time in us, levels)."""

    def __init__(self, dut, mask):
        self.dut, self.mask = dut, mask
        self.log = [(now_us(), int(dut.uo_out.value) & mask)]
        self.task = cocotb.start_soon(self._run())

    async def _run(self):
        while True:
            await ValueChange(self.dut.uo_out)
            level = int(self.dut.uo_out.value) & self.mask
            if level != self.log[-1][1]:
                self.log.append((now_us(), level))

    def stop(self):
        self.task.cancel()
        self.end = now_us()
        return self.log

    def phases(self):
        """(level, length in us) of every complete phase between two changes."""
        return [(a[1], b[0] - a[0]) for a, b in zip(self.log, self.log[1:])]


def save(name, log, end, signals, unit_ns=1000):
    """A VCD of the changes. `signals` maps a name to its bit."""
    path = pathlib.Path(f"draw_{name}.vcd")
    ids = {s: chr(33 + i) for i, s in enumerate(signals)}
    text = [f"$timescale {unit_ns} ns $end", "$scope module chip $end"]
    text += [f"$var wire 1 {ids[s]} {s} $end" for s in signals] + ["$upscope $end", "$enddefinitions $end"]
    for t, level in log + [(end, log[-1][1])]:
        text.append(f"#{round((t - log[0][0]) * 1000 / unit_ns)}")
        text += [f"{level >> bit & 1}{ids[s]}" for s, bit in signals.items()]
    path.write_text("\n".join(text) + "\n")
    return path


def near(value, want, tolerance=0.01):
    return abs(value - want) <= want * tolerance


# ---------------------------------------------------------------- rc_encode: PT2262

PT2262 = {(1, 3, 1, 3): "0", (3, 1, 3, 1): "1", (1, 3, 3, 1): "f"}


@cocotb.test()
async def pt2262_sends_four_code_words(dut):
    short = 350
    p = await start(dut)
    await load(p, "pt2262_tx")
    edges = Edges(dut, 1)
    code = "0f10ff1100f1"
    digits = {"0": 0b00, "1": 0b11, "f": 0b01}
    for half in (code[:6], code[6:]):
        await p.push(sum(digits[c] << (10 - 2 * i) for i, c in enumerate(half)))
    await Timer(4 * 128 * short + 2000, unit="us")
    log = edges.stop()
    phases = edges.phases()[1:]                       # from the first rising edge
    words = [phases[i:i + 50] for i in range(0, len(phases), 50)]
    assert [len(w) for w in words] == [50, 50, 50, 49], "12 digits and the sync bit, four times"
    for word in words:
        units = [round(length / short) for _, length in word]
        assert all(near(length, unit * short) for (_, length), unit in zip(word, units))
        assert "".join(PT2262[tuple(units[i:i + 4])] for i in range(0, 48, 4)) == code
        assert units[48:] in ([1, 31], [1])
    decoded = sigrok(save("pt2262", log, edges.end, {"DATA": 0}), "rc_encode:data=DATA", "rc_encode=bits")
    if decoded is not None:
        found = [line.split(": ")[1] for line in decoded.splitlines()]
        assert found[:13] == list(code) + ["Sync"], found


# ---------------------------------------------------------------- dsi: lighting

@cocotb.test()
@cocotb.parametrize(idle=[1, 0])
async def dsi_sets_lamp_levels(dut, idle):
    half = 1e6 / 1200
    p = await start(dut)
    await load(p, "dsi_tx", IDLE=idle)
    edges = Edges(dut, 1)
    await Timer(10, unit="ms")                                     # sigrok wants an idle line first
    levels = [0x00, 0xFF, 0xA5] if idle else [0x4C]
    for level in levels:
        await p.push(level)
    await Timer(int(len(levels) * 26 * half + 1000), unit="us")
    log = edges.stop()

    def line(t):
        return [level for at, level in log if at <= t][-1]

    # The first visible edge is the middle of a start bit
    t, got = log[1][0], []
    while t is not None:
        frame = [(line(t + (2 * i - 0.5) * half), line(t + (2 * i + 0.5) * half)) for i in range(9)]
        assert all(a != b for a, b in frame), "every bit has a change in its middle"
        bits = [int(b == idle) for _, b in frame]
        assert bits[0] == 0, "the start bit is coded like a 0"
        got.append(sum(b << (7 - i) for i, b in enumerate(bits[1:])))
        assert all(line(t + (17.5 + i) * half) == idle for i in range(8)), "four stop bits"
        t = next((at for at, _ in log if at > t + 24 * half), None)
    assert got == levels
    path = save(f"dsi{idle}", log, edges.end, {"DSI": 0}, unit_ns=10000)
    polarity = "active-low" if idle else "active-high"
    decoded = sigrok(path, f"dsi:dsi=DSI:polarity={polarity}", "dsi=raw")
    if decoded is not None:
        assert [int(h, 16) for h in re.findall(r"Data: ([0-9A-F]{2})", decoded)] == levels, decoded


# ---------------------------------------------------------------- t55xx: RFID tag writer

class T5577:
    """The write decoder of the tag, from the Microchip data sheet (DS70005357B, 4.12): it counts field clocks."""

    def __init__(self, rising):
        self.memory, self.writes = {}, []
        bits, last, begin = None, None, None
        for t in rising:
            if last is None or t - last > 1.5 * 8:                    # a gap (or the field came on)
                gap = None if last is None else (t - last) / 8
                clocks = None if last is None else round((last - begin) / 8) + 1
                if gap is None:
                    pass
                elif bits is None:
                    assert clocks * 8 >= 3000, "the tag is not ready before 3 ms"
                    assert 8 <= gap <= 50, f"start gap {gap}"
                    bits = []
                else:
                    assert 8 <= gap <= 20, f"write gap {gap}"
                    assert abs(clocks - 24) <= 1 or abs(clocks - 56) <= 1, clocks
                    bits.append(int(clocks > 40))
                begin = t
            last = t
            if bits and t - begin > 64 * 8:                           # the downlink mode ends
                self.command(bits)
                bits = None
        self.powered_for = last - begin

    def command(self, bits):
        assert len(bits) == 38 and bits[:2] == [1, 0], bits
        value = int("".join(map(str, bits)), 2)
        self.memory[value & 7] = value >> 3 & 0xFFFFFFFF
        self.writes.append((value & 7, value >> 3 & 0xFFFFFFFF, value >> 35 & 1))


@cocotb.test()
async def t5577_writes_two_blocks(dut):
    p = await start(dut)
    await load(p, "t5577_write")
    edges = Edges(dut, 1)
    await p.push(0x8000, EVENT)
    await Timer(3200, unit="us")
    blocks = [(0, 0x00148040, 0), (5, 0xFF8C6501, 1)]
    for address, value, lock in blocks:
        for word in (lock << 3 | address, value >> 16, value & 0xFFFF):
            await p.push(word)
        await Timer(33000, unit="us")
    await p.push(0, EVENT)                                         # field off
    await Timer(100, unit="us")
    log = edges.stop()
    rising = [t for t, level in log[1:] if level]
    assert all(near(b - a, 8, 0.001) for a, b in zip(rising, rising[1:]) if b - a < 12), "125 kHz"
    tag = T5577(rising)
    assert tag.writes == blocks
    assert tag.powered_for > 5600, "the field stays on while the tag programs"

    options = "t55xx:data=COIL:start_gap=8:w_gap=8:em4100_decode=off"
    decoded = sigrok(save("t5577", log, edges.end, {"COIL": 0}), options, "t55xx=fields")
    if decoded is not None:
        assert re.findall(r"Lock: (\d)", decoded) == ["0", "1"], decoded
        assert [int(h, 16) for h in re.findall(r"Data: ([0-9A-F]+)", decoded)] == [b[1] for b in blocks]
        assert re.findall(r"Addr: (\d)", decoded) == ["0", "5"]


# ---------------------------------------------------------------- wiegand

def wiegand_bits(facility, card):
    data = [facility >> i & 1 for i in range(7, -1, -1)] + [card >> i & 1 for i in range(15, -1, -1)]
    return [sum(data[:12]) % 2] + data + [1 - sum(data[12:]) % 2]


@cocotb.test()
async def wiegand_reader_sends_cards(dut):
    p = await start(dut, ui=3)
    await load(p, "wiegand")
    edges = Edges(dut, 3)
    cards = [(0x5A, 0x1234), (0xFF, 0x8001)]
    for facility, card in cards:
        await p.push(facility)
        await p.push(card)
        await Timer(75000, unit="us")
    log = edges.stop()
    pulses = [(a[0], a[1], b[0] - a[0]) for a, b in zip(log[1:], log[2:]) if a[1] != 3]
    assert all(level in (1, 2) for _, level, _ in pulses), "never both lines low"
    assert all(near(length, 50) for *_, length in pulses)
    bits = [int(level == 1) for _, level, _ in pulses]            # D1 low is a 1
    assert [bits[:26], bits[26:]] == [wiegand_bits(*c) for c in cards]
    starts = [t for t, *_ in pulses]
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert all(near(g, 2000) for i, g in enumerate(gaps) if i != 25) and gaps[25] > 20000
    decoded = sigrok(save("wiegand", log, edges.end, {"D0": 0, "D1": 1}, 10000),
                     "wiegand:d0=D0:d1=D1:bitwidth_ms=4", "wiegand=state")
    if decoded is not None:
        assert re.findall(r"26 bits ([01]{26})", decoded) == ["".join(map(str, wiegand_bits(*c))) for c in cards]


@cocotb.test()
async def wiegand_controller_checks_cards(dut):
    p = await start(dut, ui=3)
    await load(p, "wiegand")

    async def swipe(bits, pulse=50, cell=1000):
        for bit in bits:
            p.set_ui(bit, 0)
            await Timer(pulse, unit="us")
            p.set_ui(bit, 1)
            await Timer(cell - pulse, unit="us")

    good, other = wiegand_bits(0xC3, 0xBEEF), wiegand_bits(0x01, 0x0002)
    broken_low, broken_high = list(good), list(good)
    broken_low[20] ^= 1
    broken_high[3] ^= 1
    await swipe(good, pulse=20, cell=250)
    assert [await p.pop(), await p.pop()] == [(DATA, 0xC3), (DATA, 0xBEEF)]
    for bad in (broken_low, broken_high):
        await Timer(40, unit="ms")
        await swipe(bad)
        assert await p.pop() == (ERR, 1)
    await Timer(40, unit="ms")
    await swipe(good[:17])                                         # a frame cut short is forgotten
    assert await p.pop() is None
    await Timer(40, unit="ms")
    await swipe(other, pulse=100)
    assert [await p.pop(), await p.pop()] == [(DATA, 0x01), (DATA, 0x0002)]
    assert await p.pop() is None


# ---------------------------------------------------------------- dcf77

def bcd(value):
    return value // 10 << 4 | value % 10


def dcf77_minute(minute, hour, day, weekday, month, year, summer):
    """The 59 bits of a minute, as the PTB describes them. Bits 1-14 carry other data."""
    def field(value, count):
        return [value >> i & 1 for i in range(count)]
    bits = [0] + field(0x1A5B, 14) + [0, 0, summer, 1 - summer, 0, 1]
    bits += field(bcd(minute), 7)
    bits += [sum(bits[21:28]) % 2]
    bits += field(bcd(hour), 6)
    bits += [sum(bits[29:35]) % 2]
    bits += field(bcd(day), 6) + field(weekday, 3) + field(bcd(month), 5) + field(bcd(year), 8)
    return bits + [sum(bits[36:58]) % 2]


def dcf77_tokens(minute, hour, day, weekday, month, year, summer):
    return [(DATA, summer << 15 | bcd(hour) << 8 | bcd(minute)), (DATA, bcd(month) << 8 | bcd(day)),
            (DATA, weekday << 8 | bcd(year))]


@cocotb.test()
async def dcf77_reads_the_time(dut):
    """1 ms of the signal takes 2 us here, so that a minute is 6 million clocks. RANDOM_DRAW.md has real time."""
    scale = 2
    p = await start(dut)
    await load(p, "dcf77_rx", TICKS=4)
    log = [(0.0, 0)]
    clock = 0

    async def send(bits):
        nonlocal clock
        for bit in bits:
            high = 200 if bit else 100
            for level, length in ((1, high), (0, 1000 - high)):
                p.set_ui(0, level)
                log.append((clock * 1000.0, level))
                clock += length
                await Timer(length * scale, unit="us")
        clock += 1000                                              # second 59 has no pulse
        await Timer(1000 * scale, unit="us")

    times = [(59, 23, 31, 7, 12, 28, 0), (7, 14, 26, 5, 6, 26, 1)]
    await send(dcf77_minute(*times[0])[37:])                       # switched on in the middle of a minute
    assert await p.pop() == (ERR, 1)
    for at in times:
        await send(dcf77_minute(*at))
        assert [await p.pop() for _ in range(3)] == dcf77_tokens(*at)
        assert await p.pop() is None
    wrong = dcf77_minute(*times[0])
    wrong[33] ^= 1
    await send(wrong)
    assert await p.pop() == (ERR, 3)

    decoded = sigrok(save("dcf77", log, clock * 1000.0, {"DATA": 0}, 1000000), "dcf77:data=DATA", "dcf77=fields")
    if decoded is not None:
        def read(name):
            return [int(v) for v in re.findall(rf"{name}: (\d+)", decoded)][:2]
        minutes, hours, days, weekdays, months, years, _ = zip(*times)
        assert read("Minutes") == list(minutes) and read("Hours") == list(hours), decoded
        assert read("Day") == list(days) and read("Day of week") == list(weekdays)
        assert read("Month") == list(months) and read("Year") == list(years)


# ---------------------------------------------------------------- parallel, four lines

@cocotb.test()
@cocotb.parametrize(half=[40, 50])
async def parallel_bus_of_four_lines(dut, half):
    """12.5 and 10 MHz. The bus does not run in step with the chip's clock."""
    p = await start(dut)
    await load(p, "parallel4_rx")
    count = 768
    items = [(i * 7 + (i >> 4) * 5 + 3) & 15 for i in range(count)]
    log = [(0.0, 0)]
    await Timer(7, unit="ns")
    base = get_sim_time("ns")
    for item in items:
        p.ui = p.ui & ~0x8F | item
        dut.ui_drv.value = p.ui
        log.append(((get_sim_time("ns") - base) / 1000 + 1, item))
        await Timer(half, unit="ns")
        p.ui |= 0x80
        dut.ui_drv.value = p.ui
        log.append(((get_sim_time("ns") - base) / 1000 + 1, item | 0x80))
        await Timer(half, unit="ns")
    await ClockCycles(dut.clk, 400)
    assert await p.pop() == (EVENT, count)
    assert not any(await p.read(0x0010, 4)), "no unit lost a word"
    low, high = [], []
    for part in range(0, 96, 16):
        low += await p.read(SRAM + 320 + part, 16)
        high += await p.read(SRAM + 416 + part, 16)
    got = []
    for g in range(count // 16):
        lines = [low[2 * g], low[2 * g + 1], high[2 * g], high[2 * g + 1]]
        got += [sum((word >> (15 - i) & 1) << n for n, word in enumerate(lines)) for i in range(16)]
    assert got == items
    path = save(f"parallel{half}", log, log[-1][0] + 1, {"D0": 0, "D1": 1, "D2": 2, "D3": 3, "CLK": 7}, 10)
    decoded = sigrok(path, "parallel:clk=CLK:d0=D0:d1=D1:d2=D2:d3=D3", "parallel=items")
    if decoded is not None:
        assert [int(line.split(": ")[1], 16) for line in decoded.splitlines()] == items[:-1]


# ================================================================ second draw

async def host_in_step(p, count):
    return [await p.pop() for _ in range(count)]


async def uart_send(p, pin, frames, bit_ns):
    """Frames are lists of line levels, one per bit. The bit time is not in step with the chip's clock."""
    for frame in frames:
        for level in frame:
            p.set_ui(pin, level)
            await Timer(round(bit_ns, 1), unit="ns", round_mode="round")


# ---------------------------------------------------------------- sbus

def sbus_frame(channels, flags, header=0x0F, footer=0x00):
    value = sum(c << (11 * i) for i, c in enumerate(channels))
    return bytes([header]) + value.to_bytes(22, "little") + bytes([flags, footer])


def sbus_line(byte):
    bits = [byte >> i & 1 for i in range(8)]
    normal = [0] + bits + [sum(bits) % 2, 1, 1]                    # 8E2
    return [1 - b for b in normal]                                 # inverted on the wire


@cocotb.test()
@cocotb.parametrize(error=[-0.015, 0.0, 0.015])
async def sbus_reads_sixteen_channels(dut, error):
    p = await start(dut)
    await load(p, "sbus_rx")
    bit = 10000 * (1 + error)
    await Timer(3, unit="ms")

    async def send(data, spoil=None):
        lines = [sbus_line(b) for b in data]
        if spoil:
            lines[spoil[0]][spoil[1]] ^= 1
        await uart_send(p, 0, lines, bit)
        await Timer(4, unit="ms")

    frames = [([(i * 337 + 172) % 2048 for i in range(16)], 0x00), ([2047, 0] * 8, 0x0F),
              ([1 << (i % 11) for i in range(16)], 0x08)]
    await send(sbus_frame(*frames[0])[9:])                         # switched on inside a frame
    assert await p.pop() is None
    for channels, flags in frames:
        # the frame ends while the host reads it
        await send(sbus_frame(channels, flags))
        assert await host_in_step(p, 17) == [(DATA, c) for c in channels] + [(EVENT, flags)]
    good = sbus_frame(*frames[0])
    await send(good, spoil=(7, 4))                                 # parity
    await send(good, spoil=(7, 10))                                # stop bit
    await send(b"\x0E" + good[1:])
    await send(good[:-1] + b"\x01")
    await send(good[:20])
    assert await p.pop() is None
    await send(sbus_frame(*frames[2]))
    assert (await host_in_step(p, 17))[-1] == (EVENT, 0x08)


# ---------------------------------------------------------------- one bidirectional wire on uio0

class Bus:
    """uio0 with a resistor to `pull`. The peer drives with `drive(level or None)`. Every change is logged."""

    def __init__(self, dut, pull=1):
        self.dut, self.pull, self.peer, self.log, self.fights = dut, pull, None, [], []
        self.update()
        cocotb.start_soon(self._watch(dut.uio_out))
        cocotb.start_soon(self._watch(dut.uio_oe))

    async def _watch(self, signal):
        while True:
            await ValueChange(signal)
            self.update()

    def chip(self):
        return int(self.dut.uio_out.value) & 1 if int(self.dut.uio_oe.value) & 1 else None

    def drive(self, level):
        self.peer = level
        self.update()

    def update(self):
        chip = self.chip()
        if chip is not None and self.peer is not None:
            self.fights.append((get_sim_time("ns"), chip, self.peer))
        drivers = [v for v in (chip, self.peer) if v is not None]
        level = min(drivers) if drivers else self.pull
        if not self.log or self.log[-1][1] != level:
            self.log.append((get_sim_time("ns"), level))
            self.dut.uio_in.value = level
        self.level = level


# ---------------------------------------------------------------- dynamixel_2

def crc16_dynamixel(data):
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x8005 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


class Servo:
    """The servo side of Protocol 2.0 at 1 Mbaud, from the e-Manual: ping and its status packet."""

    def __init__(self, bus, ident, model, firmware, delay_us=20, spoil=None, bit=1000):
        self.bus, self.ident, self.reply, self.spoil = bus, ident, (model, firmware), spoil
        self.delay, self.bit, self.seen, self.released = delay_us, bit, [], []
        cocotb.start_soon(self._run())

    async def byte(self):
        while self.bus.level or self.bus.chip() is None:
            await ValueChange(self.bus.dut.uio_in)
        await Timer(self.bit * 3 // 2, unit="ns")
        value = 0
        for i in range(8):
            value |= self.bus.level << i
            await Timer(self.bit, unit="ns")
        assert self.bus.level and self.bus.chip() == 1, "stop bit is driven"
        return value

    async def _run(self):
        while True:
            packet = bytes([await self.byte() for _ in range(10)])
            self.seen.append(packet)
            assert packet[:4] == b"\xff\xff\xfd\x00" and packet[5:8] == b"\x03\x00\x01", packet.hex()
            assert packet[8] | packet[9] << 8 == crc16_dynamixel(packet[:8])
            await Timer(self.bit, unit="ns")
            self.released.append(self.bus.chip() is None)
            if packet[4] != self.ident:
                continue
            await Timer(self.delay, unit="us")
            model, firmware = self.reply
            body = b"\xff\xff\xfd\x00" + bytes([self.ident, 7, 0, 0x55, 0, model & 255, model >> 8, firmware])
            answer = bytearray(body + crc16_dynamixel(body).to_bytes(2, "little"))
            if self.spoil is not None:
                answer[self.spoil] ^= 0x10
            for b in answer:
                for level in [0] + [b >> i & 1 for i in range(8)] + [1]:
                    self.bus.drive(level)
                    await Timer(self.bit, unit="ns")
            self.bus.drive(None)


@cocotb.test()
async def dynamixel_pings_a_servo(dut):
    assert crc16_dynamixel(bytes.fromhex("fffffd00010300 01".replace(" ", ""))) == 0x4E19, "e-Manual example"
    p = await start(dut, uio=1)
    bus = Bus(dut)
    await load(p, "dynamixel2_ping")
    servo = Servo(bus, 1, 0x0406, 0x26)
    for bit, delay in ((1000, 20), (1010, 500), (990, 5)):
        servo.bit, servo.delay = 1000, delay
        await p.push(1)
        await Timer(110, unit="us")
        servo.bit = bit
        await Timer(170 + delay, unit="us")
        servo.bit = 1000
        assert await host_in_step(p, 4) == [(DATA, 1), (DATA, 0), (DATA, 0x0406), (DATA, 0x26)]
    for place in (2, 5, 9, 12):
        servo.spoil, servo.delay = place, 20
        await p.push(1)
        await Timer(600, unit="us")
        assert await p.pop() == (ERR, 1), place
        assert await p.pop() is None
        await Timer(300, unit="us")
    servo.spoil = None
    await p.push(7)
    await Timer(5, unit="ms")
    assert await p.pop() == (ERR, 2)
    await p.push(1)
    await Timer(400, unit="us")
    assert await host_in_step(p, 4) == [(DATA, 1), (DATA, 0), (DATA, 0x0406), (DATA, 0x26)]
    assert all(servo.released) and len(servo.released) == 9 and not bus.fights


# ---------------------------------------------------------------- i3c_sdr

class I3CTarget:
    """Follows SCL and SDA by their edges only, checks the parity bits and obeys the broadcast commands it knows.

    It starts as a new device does: with a static address and no dynamic one. It always acknowledges 0x7E, and a
    dynamic address only while it has it.
    """

    ENEC, DISEC, RSTDAA = 0x00, 0x01, 0x06                         # Microchip PIC18-Q20 data sheet, 37.2.7.2
    SETAASA = 0x29                                                 # ST AN5879: static addresses become dynamic

    def __init__(self, dut, bus, static):
        self.dut, self.bus, self.static, self.address = dut, bus, static, None
        self.events, self.high, self.low, self.open_low = [], [], [], []
        self.last = get_sim_time("ns")
        cocotb.start_soon(self._scl())
        cocotb.start_soon(self._sda())
        self.bits, self.mode, self.driving = [], None, False
        self.fresh, self.broadcast, self.command = False, False, None
        self.interrupts = 0x0B                                     # events it may raise: hot-join, role, interrupt
        self.setup = []

    async def _sda(self):
        while True:
            await ValueChange(self.dut.uio_in)
            self.changed = get_sim_time("ns")
            if int(self.dut.uo_out.value) & 1 and self.changed > self.last:
                if self.bus.level == 0:
                    self.fresh = self.mode is None
                    self.events.append("S" if self.fresh else "Sr")
                    self.bits, self.mode = [], "address"
                else:
                    self.events.append("P")
                    self.mode = None

    async def _scl(self):
        level = int(self.dut.uo_out.value) & 1
        while True:
            await ValueChange(self.dut.uo_out)
            now = int(self.dut.uo_out.value) & 1
            if now == level:
                continue
            level, t = now, get_sim_time("ns")
            (self.low if level else self.high).append(round(t - self.last, 3))
            self.last = t
            if level:
                self.rise()
            else:
                await Timer(12, unit="ns")                         # tSCO of a target
                self.fall()

    def rise(self):
        if self.mode in (None, "not mine"):
            return
        self.setup.append(get_sim_time("ns") - self.bus.log[-1][0])
        # SDA is open drain in the whole address after a START, where devices may arbitrate, and in the ACK of every
        # address, but not in an address after a repeated START (MIPI I3C FAQ; Microchip I3CC, SCL timings)
        if self.mode == "address" and (self.fresh or len(self.bits) == 8):
            self.open_low.append(self.low[-1])
            assert self.bus.chip() != 1, "SDA is open drain here: the chip may pull it low or let go"
        self.bits.append(self.bus.level)
        if len(self.bits) == 9:
            value = int("".join(map(str, self.bits[:8])), 2)
            if self.mode == "address":
                self.events.append(("A", value >> 1, value & 1, "ACK" if self.bits[8] == 0 else "NACK"))
                self.mode = "data" if self.bits[8] == 0 else "not mine"        # until the next START or STOP
                self.broadcast, self.command = value >> 1 == 0x7E, None
            else:
                parity = sum(self.bits) % 2 == 1
                self.events.append(("D", value, parity))
                if self.broadcast and parity:
                    self.obey(value)
            self.bits = []

    def obey(self, value):
        """The first byte after 0x7E is a command. ENEC and DISEC have one more byte, which names the events."""
        if self.command is None:
            self.command = value
            assert value in (self.ENEC, self.DISEC, self.RSTDAA, self.SETAASA), f"unknown command {value:#x}"
            if value == self.RSTDAA:
                self.address = None
            if value == self.SETAASA:
                self.address = self.static
        else:
            assert self.command in (self.ENEC, self.DISEC), f"command {self.command:#x} has no data"
            self.interrupts = self.interrupts | value if self.command == self.ENEC else self.interrupts & ~value

    def fall(self):
        if self.driving:
            self.bus.drive(None)
            self.driving = False
        if self.mode == "address" and len(self.bits) == 8:
            value = int("".join(map(str, self.bits[:7])), 2)
            if value in (0x7E, self.address):
                self.bus.drive(0)
                self.driving = True


@cocotb.test()
async def i3c_writes_at_12_5_mhz(dut):
    p = await start(dut, uio=1)
    bus = Bus(dut)
    await load(p, "i3c_controller")
    CTRL = TAGS["CTRL"]
    await Timer(5, unit="us")
    target = I3CTarget(dut, bus, 0x2A)
    data = [0x00, 0xFF, 0x01, 0x5A, 0x80]

    async def send(*transfers):
        """Each transfer is a broadcast command, a private write, and the answer its address must get."""
        target.events.clear()
        want, replies = [], []
        for command, address, data, answer in transfers:
            await p.push(0, EVENT)
            for b in command:
                await p.push(b)
            await p.push(address, CTRL)
            for b in data:
                await p.push(b)
            await p.push(0x8000, EVENT)
            want += ["S", ("A", 0x7E, 0, "ACK")] + [("D", b, True) for b in command]
            want += ["Sr", ("A", address, 0, answer)] + [("D", b, True) for b in data] + ["P"]
            replies += [(DATA, 0), (DATA, 0 if answer == "ACK" else 1)]
        await Timer(5, unit="us")
        assert target.events == want, target.events
        assert await host_in_step(p, len(replies)) == replies
        assert await p.pop() is None

    # SETAASA turns the static address into the dynamic one. DISEC forbids interrupts, which the program cannot take
    await send(([target.SETAASA], 0x2A, data, "ACK"), ([target.DISEC, 0x0B], 0x2A, data, "ACK"))
    assert target.interrupts == 0
    await send(([target.DISEC, 0x0B], 0x11, [], "NACK"))           # nobody has this address
    await send(([target.RSTDAA], 0x2A, [], "NACK"))                # the target has just lost its address
    await send(([target.SETAASA], 0x2A, data, "ACK"))
    dut._log.info(f"SCL high {min(target.high)}..{max(target.high)} ns, shortest low {min(target.low)} ns and "
                  f"{min(target.open_low)} ns in open drain, shortest setup {min(target.setup)} ns, "
                  f"fights {bus.fights[:4]}")
    assert min(target.high) >= 24 and min(target.low) >= 24, "tDIG_H and tDIG_L"
    assert min(target.high) == min(target.low) == 40, "12.5 MHz"
    assert min(target.open_low) >= 200, "tLOW_OD, as I3C_BUS_TLOW_OD_MIN_NS in Linux's include/linux/i3c/master.h"
    assert min(target.setup) >= 3 and not [f for f in bus.fights if f[1] != f[2]]


# ---------------------------------------------------------------- swo

def itm(port, value, size):
    return bytes([port << 3 | {1: 1, 2: 2, 4: 3}[size]]) + value.to_bytes(size, "little")


def swo_line(data):
    """Half bits of one burst (ARM DDI 0314H, table 11-11): 1 is high-low, 0 is low-high, up to 8 bytes."""
    bits = [1] + [b >> i & 1 for b in data for i in range(8)]
    return [half for bit in bits for half in (bit, 1 - bit)] + [0, 0]


@cocotb.test()
@cocotb.parametrize(error=[-0.01, 0.0, 0.01])
async def swo_decodes_itm_packets(dut, error):
    p = await start(dut)
    await load(p, "swo_rx")
    half = 500 * (1 + error)
    await Timer(20, unit="us")
    dwt = bytes([0x47]) + (0x080012F4).to_bytes(4, "little")       # hardware source: PC sample, id 8
    stream = [
        (bytes(5) + b"\x80", []),                                 # synchronisation
        (itm(0, 0x41, 1), [(EVENT, 0x01), (DATA, 0x41)]),
        (itm(3, 0xBEEF, 2), [(EVENT, 0x1A), (DATA, 0xBEEF)]),
        (itm(31, 0x12345678, 4), [(EVENT, 0xFB), (DATA, 0x5678), (DATA, 0x1234)]),
        (b"\xC0\x85\x03", []),                                   # local time stamp with two bytes
        (b"\x20", []),                                            # short time stamp
        (dwt, [(EVENT, 0x47), (DATA, 0x12F4), (DATA, 0x0800)]),
        (b"\x70", [(ERR, 0x70)]),                                 # overflow
        (itm(1, 0, 4), [(EVENT, 0x0B), (DATA, 0), (DATA, 0)]),
        (itm(2, 0xFF, 1), [(EVENT, 0x11), (DATA, 0xFF)]),
    ]
    data, want = b"".join(s for s, _ in stream), [t for _, ts in stream for t in ts]
    got = []

    async def host():
        while True:
            token = await p.pop()
            if token:
                got.append(token)

    reader = cocotb.start_soon(host())
    for size in (8, 3, 1):                                         # bytes per burst
        got.clear()
        for i in range(0, len(data), size):
            await uart_send(p, 0, [swo_line(data[i:i + size])], half)
            await Timer(6 if size == 8 else 3, unit="us")
        await Timer(60, unit="us")
        assert got == want, (size, got)
    reader.cancel()


# ---------------------------------------------------------------- espi

def crc8(data):
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 7 if crc & 0x80 else crc << 1) & 0xFF
    return crc


class ESPITarget:
    """Samples on the rising clock and drives `delay` ns after the falling clock, give or take `jitter` ns (single I/O).

    It also keeps the shortest of each time on the wire, in ns, for the 20 MHz column of table 23 in Intel's
    specification 1.6.
    """

    LEAST = {"tCK": 50, "tCKH": 20, "tCKL": 20, "tSLCH": 75, "tCLSH": 50, "tSHSL": 50, "tDVCH": 12, "tCHDX": 12}
    SLOWEST_ANSWER = 20                                            # tCLQV

    def __init__(self, dut, p, delay, jitter):
        self.p, self.delay, self.jitter, self.rng, self.least = p, delay, jitter, random.Random(5), {}
        self.registers = {0x0008: 0x03070001, 0x0004: 0x01, 0x0010: 0xA55A1331, 0x0020: 0, 0x0040: 0xFFFFFF3F}
        self.waits, self.spoil, self.refuse, self.frames = 0, False, None, []
        self.dut = dut
        cocotb.start_soon(self._run())

    def time(self, name, value):
        value = round(value, 3)                                    # ps: the difference of two floats can be 49.99999
        self.least[name] = min(value, self.least.get(name, value))

    async def _run(self):
        old = int(self.dut.uo_out.value)
        rx, tx, falls, rises = [], [], 0, []
        selected = released = fall = data = None
        while True:
            await ValueChange(self.dut.uo_out)
            new = int(self.dut.uo_out.value)
            t = get_sim_time("ns")
            if old & ~new & 4:
                rx, tx, falls, rises, selected, data = [], [], 0, [], t, t
                if released is not None:
                    self.time("tSHSL", t - released)
            if new & ~old & 4:
                self.time("tCLSH", t - fall)
                self.frames.append((bytes(int("".join(map(str, rx[i:i + 8])), 2) for i in range(0, 32, 8)), rises))
                released = t
                cocotb.start_soon(self._out(1))
            if not new & 4:
                if (new ^ old) & 2:
                    data = t
                    if rises:
                        self.time("tCHDX", t - rises[-1])
                if new & ~old & 1:
                    if rises:
                        self.time("tCK", t - rises[-1])
                        self.time("tCKL", t - fall)
                    else:
                        self.time("tSLCH", t - selected)
                    rises.append(t)
                    assert len(rises) != 33 or new & 2, "IO0 is high in the first clock of the turn-around"
                    if len(rx) < 32:
                        self.time("tDVCH", t - data)
                        rx.append(new >> 1 & 1)
                if old & ~new & 1:
                    self.time("tCKH", t - rises[-1])
                    falls, fall = falls + 1, t
                    if falls == 32:
                        tx = self.answer(bytes(int("".join(map(str, rx[i:i + 8])), 2) for i in range(0, 32, 8)))
                    if falls >= 34:                                # after two clocks of turn-around
                        cocotb.start_soon(self._out(tx.pop(0) if tx else 1))
            old = new

    async def _out(self, level):
        late = self.delay + self.rng.uniform(-self.jitter, self.jitter)
        await Timer(round(max(0.1, late), 2), unit="ns", round_mode="round")
        self.p.ui = self.p.ui & ~1 | level
        self.dut.ui_drv.value = self.p.ui

    def answer(self, command):
        address = command[1] << 8 | command[2]
        if command[0] != 0x21 or crc8(command[:3]) != command[3] or address not in self.registers:
            return []                                              # no response
        if self.refuse:
            body = bytes([self.refuse, 0x0F, 0x03])
        else:
            body = b"\x08" + self.registers[address].to_bytes(4, "little") + b"\x0F\x03"
        out = b"\x0F" * self.waits + body + bytes([crc8(body) ^ (4 if self.spoil else 0)])
        return [b >> i & 1 for b in out for i in range(7, -1, -1)]


@cocotb.test()
@cocotb.parametrize((("delay", "jitter"), [(0, 3), (8, 0), (ESPITarget.SLOWEST_ANSWER, 0), (22, 3)]))
async def espi_reads_configuration(dut, delay, jitter):
    """The program wants the chip at 40 MHz. Registers hold up to 30 ones and 32 zeros in a row."""
    cocotb.start_soon(Clock(dut.clk, 25, unit="ns").start())
    p = await start(dut, ui=1, clock=False)
    await load(p, "espi_get_config")
    target = ESPITarget(dut, p, delay, jitter)
    await Timer(3, unit="us")

    async def ask(address, count):
        await p.push(address)
        await Timer(40, unit="us")
        got = await host_in_step(p, count)
        assert await p.pop() is None
        return got

    for waits in (0, 1, 2, 5, 16):
        target.waits = waits
        for address, value in target.registers.items():
            assert await ask(address, 3) == [(DATA, value & 0xFFFF), (DATA, value >> 16), (DATA, 0x030F)], waits
            command, rises = target.frames[-1]
            assert command[:3] == bytes([0x21, address >> 8, address & 255])
            assert len(rises) == 98 + 8 * waits
            assert near((rises[-1] - rises[0]) / (len(rises) - 1), 50, 0.02), "20 MHz"
    target.waits, target.registers[0x0044] = 0, 0xFFFFFFFF
    assert await ask(0x0044, 1) == [(ERR, 0x200)]                  # more ones in a row than the receiver can follow
    target.spoil = True
    assert await ask(0x0008, 1) == [(ERR, 0x200)]
    target.spoil, target.refuse = False, 0x02
    assert await ask(0x0008, 1) == [(ERR, 0x02)]
    target.refuse = None
    assert await ask(0x0F00, 1) == [(ERR, 0x100)]                  # nobody answers
    assert await ask(0x0010, 3) == [(DATA, 0x1331), (DATA, 0xA55A), (DATA, 0x030F)]
    dut._log.info(f"answers after {delay} ns, shortest times in ns: {target.least}")
    for name, least in target.LEAST.items():
        assert target.least[name] >= least, name


# ---------------------------------------------------------------- cjtag

class CJTAGTarget:
    """A TAP.7 adapter with OScan1 in front of a JTAG TAP with an IDCODE (IEEE 1149.7 as publicly described)."""

    NEXT = {"reset": ("idle", "reset"), "idle": ("idle", "sdr"), "sdr": ("cdr", "sir"), "cdr": ("shdr", "e1dr"),
            "shdr": ("shdr", "e1dr"), "e1dr": ("pdr", "udr"), "pdr": ("pdr", "e2dr"), "e2dr": ("shdr", "udr"),
            "udr": ("idle", "sdr"), "sir": ("sir", "reset")}

    def __init__(self, dut, bus, idcode):
        self.dut, self.bus, self.idcode = dut, bus, idcode
        self.online, self.state, self.toggles, self.log = "offline", "shdr", 0, []
        self.bits, self.phase, self.dr, self.tms = [], 0, 0, 0
        cocotb.start_soon(self._tckc())
        cocotb.start_soon(self._tmsc())

    async def _tmsc(self):
        while True:
            await ValueChange(self.dut.uio_in)
            if int(self.dut.uo_out.value) & 1 and self.bus.peer is None:
                self.toggles += 1

    async def _tckc(self):
        level = int(self.dut.uo_out.value) & 1
        while True:
            await ValueChange(self.dut.uo_out)
            now = int(self.dut.uo_out.value) & 1
            if now == level:
                continue
            level = now
            self.rise() if level else self.fall()

    def rise(self):
        self.toggles = 0
        self.sample = self.bus.level

    def fall(self):
        if self.toggles >= 4:
            self.log.append(self.toggles)
            self.online = "offline" if self.toggles >= 8 or self.toggles < 6 else "activate"
            self.bits, self.phase = [], 0
            return
        if self.online == "activate":
            self.bits.append(self.sample)
            if len(self.bits) == 12:
                value = sum(b << i for i, b in enumerate(self.bits))
                self.log.append(value)
                self.online = "oscan1" if value & 0xFF == 0x8C else "offline"
        elif self.online == "oscan1":
            if self.phase == 0:
                self.tdi = 1 - self.sample
            elif self.phase == 1:
                self.tms = self.sample
                self.bus.drive(self.dr & 1 if self.state == "shdr" else 1)
            else:
                self.bus.drive(None)
                if self.state == "shdr":
                    self.dr = self.dr >> 1 | self.tdi << 31
                elif self.state == "cdr":
                    self.dr = self.idcode
                self.state = self.NEXT[self.state][self.tms]
            self.phase = (self.phase + 1) % 3


@cocotb.test()
@cocotb.parametrize(check=[0, 4])
async def cjtag_reads_the_idcode(dut, check):
    p = await start(dut, uio=1)
    bus = Bus(dut)
    await load(p, "cjtag_idcode", CHECK=check)
    target = CJTAGTarget(dut, bus, 0x4BA00477)
    for idcode in (0x4BA00477, 0x20000913, 0x8000_0001):
        target.idcode, target.log = idcode, []
        await p.push(0, EVENT)
        await Timer(300, unit="us")
        assert target.log == [10, 6, check << 8 | 0x8C], target.log
        assert await host_in_step(p, 2) == [(DATA, idcode & 0xFFFF), (DATA, idcode >> 16)]
        assert await p.pop() is None
        assert target.state == "idle" and target.dr == 0xFFFFFFFF
    assert not bus.fights, bus.fights[:4]


# ---------------------------------------------------------------- profibus_dp

def profibus_line(byte):
    bits = [byte >> i & 1 for i in range(8)]
    return [0] + bits + [sum(bits) % 2, 1]


def sd1(destination, source, function):
    return bytes([0x10, destination, source, function, (destination + source + function) & 0xFF, 0x16])


@cocotb.test()
@cocotb.parametrize(error=[-0.003, 0.0, 0.003])
async def profibus_answers_the_master(dut, error):
    p = await start(dut, ui=1)
    await load(p, "profibus_status")
    bit = 2000 / 3
    edges = Edges(dut, 3)
    await Timer(50, unit="us")

    async def ask(telegram, spoil=None):
        lines = [profibus_line(b) for b in telegram]
        if spoil:
            lines[spoil[0]][spoil[1]] ^= 1
        await uart_send(p, 0, lines, bit * (1 + error))
        begin = now_us()
        mark = len(edges.log)
        await Timer(110, unit="us")
        return begin, edges.log[mark:]

    def read(log):
        """The answer: bytes, the time of the first start bit, and the driver enable times."""
        def line(t):
            return [level for at, level in log if at <= t][-1]
        first = next(t for t, level in log if level == 2)
        on = next(t for t, level in log if level & 2)
        off = log[-1][0]
        out = []
        for i in range(6):
            levels = [line(first + (11 * i + j + 0.5) * bit / 1000) for j in range(11)]
            assert all(level & 2 for level in levels), "the driver is on"
            bits = [level & 1 for level in levels]
            byte = sum(b << k for k, b in enumerate(bits[1:9]))
            assert bits == profibus_line(byte)
            out.append(byte)
        return bytes(out), first, on, off

    for master in (2, 1, 126):
        begin, log = await ask(sd1(5, master, 0x49))
        answer, first, on, off = read(log)
        assert answer == sd1(master, 5, 0x00)
        assert 11 <= (first - begin) * 1000 / bit <= 60, "station delay"
        assert first - on > 0.5 * bit / 1000 and log[-1][1] == 1
        assert 0 <= off - (first + 66 * bit / 1000) < 11 * bit / 1000
        assert await p.pop() == (DATA, master)
    good = sd1(5, 2, 0x49)
    for bad, spoil in ((sd1(6, 2, 0x49), None), (good[:4] + b"\x51\x16", None), (good, (2, 3)), (good, (3, 10)),
                       (good[:5] + b"\x17", None), (b"\x68" + good[1:], None), (sd1(5, 2, 0x4D), None)):
        _, log = await ask(bad, spoil)
        assert not log, "no answer"
        assert await p.pop() is None
    _, log = await ask(good)
    assert read(log)[0] == sd1(2, 5, 0)


# ================================================================ first draw: usb_power_delivery

PD_SYMBOLS = [0b11110, 0b01001, 0b10100, 0b10101, 0b01010, 0b01011, 0b01110, 0b01111,
              0b10010, 0b10011, 0b10110, 0b10111, 0b11010, 0b11011, 0b11100, 0b11101]
SYNC1, SYNC2, PD_EOP, RST1, RST2 = 0b11000, 0b10001, 0b01101, 0b00111, 0b11001


class PDSource:
    """The source side of the CC wire, from the USB PD description: biphase mark code, 4b5b, CRC-32 (zlib)."""

    def __init__(self, dut, bus, rate=1.0):
        self.dut, self.bus, self.bit = dut, bus, 1e9 / 300e3 / rate
        self.received, self.errors, self.times, self.sent_end, self.gaps = [], [], [], 0, []
        cocotb.start_soon(self._listen())

    async def send_bits(self, bits):
        level = 0
        half = round(self.bit / 2, 1)
        for bit in bits:
            level ^= 1
            self.bus.drive(level)
            await Timer(half, unit="ns", round_mode="round")
            level ^= bit
            self.bus.drive(level)
            await Timer(half, unit="ns", round_mode="round")
        self.sent_end = get_sim_time("ns")
        level ^= 1
        self.bus.drive(level)
        await Timer(1500, unit="ns")
        self.bus.drive(0)
        await Timer(1500, unit="ns")
        self.bus.drive(None)

    async def send(self, header, objects=(), spoil=False):
        data = header.to_bytes(2, "little") + b"".join(o.to_bytes(4, "little") for o in objects)
        data += (zlib.crc32(data) ^ spoil).to_bytes(4, "little")
        symbols = [SYNC1] * 3 + [SYNC2] + [PD_SYMBOLS[n] for b in data for n in (b & 15, b >> 4)] + [PD_EOP]
        await self.send_bits([0, 1] * 32 + [s >> i & 1 for s in symbols for i in range(5)])

    async def hard_reset(self):
        await self.send_bits([0, 1] * 32 + [s >> i & 1 for s in (RST1, RST1, RST1, RST2) for i in range(5)])

    async def _listen(self):
        """Every burst that the chip drives, decoded from the times of its changes."""
        while True:
            while self.bus.chip() is None:
                await ValueChange(self.dut.uio_oe)
            begin, mark = get_sim_time("ns"), len(self.bus.log) - 1
            while self.bus.chip() is not None:
                await ValueChange(self.dut.uio_oe)
            end = get_sim_time("ns")
            log = [t for t, _ in self.bus.log[mark:] if t >= begin - 1]
            self.gaps.append(begin - self.sent_end)
            try:
                self.received.append(self.decode(log, end))
                self.times.append((begin, end))
            except AssertionError as problem:
                self.errors.append(str(problem) or "bad packet")

    def decode(self, changes, end):
        ui, bits, i = 1e9 / 300e3, [], 0
        while i + 1 < len(changes):
            first = (changes[i + 1] - changes[i]) / ui
            if abs(first - 1) < 0.1:
                bits.append(0)
                i += 1
            else:
                assert abs(first - 0.5) < 0.1, f"phase of {first} bits"
                if i + 2 >= len(changes):
                    break                                          # the closing edge and the final low
                assert abs((changes[i + 2] - changes[i]) / ui - 1) < 0.1
                bits.append(1)
                i += 2
        assert bits[:64] == [0, 1] * 32, "preamble"
        symbols = [sum(b << k for k, b in enumerate(bits[j:j + 5])) for j in range(64, len(bits) - 4, 5)]
        assert symbols[:4] == [SYNC1] * 3 + [SYNC2] and PD_EOP in symbols, symbols
        stop = symbols.index(PD_EOP)
        nibbles = [PD_SYMBOLS.index(s) for s in symbols[4:stop]]
        data = bytes(a | b << 4 for a, b in zip(nibbles[::2], nibbles[1::2]))
        assert zlib.crc32(data[:-4]) == int.from_bytes(data[-4:], "little"), "CRC"
        assert end - changes[-1] >= 1000, "low for tHoldLowBMC"
        words = [int.from_bytes(data[k:k + 4], "little") for k in range(2, len(data) - 4, 4)]
        assert len(words) == (data[1] >> 4 & 7)
        return int.from_bytes(data[:2], "little"), words

    async def expect(self, count, limit_us):
        for _ in range(limit_us // 5):
            if len(self.received) + len(self.errors) >= count:
                break
            await Timer(5, unit="us")
        assert not self.errors, self.errors
        assert len(self.received) == count, self.received
        return self.received[-1]


def pd_header(kind, ident, count=0, rev=2):
    return kind | 1 << 5 | rev << 6 | 1 << 8 | ident << 9 | count << 12


def pd_fixed(volts, amps):
    return round(volts * 20) << 10 | round(amps * 100)


@cocotb.test()
@cocotb.parametrize(rate=[0.9, 1.0, 1.1])
async def usb_pd_sink_negotiates(dut, rate):
    p = await start(dut)
    bus = Bus(dut, pull=0)
    await load(p, "usb_pd_sink")
    source = PDSource(dut, bus, rate)
    begin = get_sim_time("ns")
    caps = [pd_fixed(5, 3), pd_fixed(9, 3), pd_fixed(15, 3), pd_fixed(20, 5), 0xC0DC213C]
    good_crc = [0x0081 | ident << 9 for ident in range(8)]         # sink, revision 3
    seen = 0

    async def message(kind, ident, objects=(), **options):
        nonlocal seen
        await source.send(pd_header(kind, ident, len(objects)), objects, **options)
        seen += 1
        assert await source.expect(seen, 700) == (good_crc[ident], [])
        assert 25_000 <= source.gaps[-1] <= 195_000, "gap before an answer"

    async def request(ident, position, amps, mismatch=0):
        """The request follows its GoodCRC, and the source acknowledges it."""
        nonlocal seen
        seen += 1
        header, words = await source.expect(seen, 2000)
        assert header == 0x1082 | ident << 9
        value = round(amps * 100)
        assert words == [position << 28 | mismatch << 26 | value << 10 | value], hex(words[0])

    async def acknowledge(ident):
        await Timer(40, unit="us")
        await source.send(pd_header(1, ident))

    await p.push(20 * 15)                                          # 15 V, 2.5 A
    await p.push(250)
    await message(1, 0, caps)
    await request(0, 3, 2.5)
    await acknowledge(0)
    assert await p.pop() == (DATA, 3)
    await Timer(300, unit="us")
    await message(3, 1)                                            # accept
    assert await p.pop() == (EVENT, 3)
    await Timer(500, unit="us")
    await message(6, 2)                                            # power ready
    await Timer(50, unit="us")
    assert await p.pop() == (EVENT, 6)
    await message(6, 2)                                            # the source missed the GoodCRC
    await Timer(50, unit="us")
    assert await p.pop() is None
    # damaged packets get no answer
    await source.send(pd_header(6, 3), spoil=1)
    await Timer(1200, unit="us")
    await source.expect(seen, 5)
    # 12 V is not on offer: 5 V and the mismatch bit, and the request is repeated when nobody answers
    await p.push(20 * 12)
    await p.push(400)
    await message(1, 3, caps)
    first = len(source.times)
    for _ in range(3):
        await request(1, 1, 3, mismatch=1)
    times = source.times[first:]
    waits = [(b[0] - a[1]) / 1000 for a, b in zip(times, times[1:])]
    dut._log.info(f"answers after {min(source.gaps) / 1000:.0f} to {max(source.gaps[:1]) / 1000:.0f} us, "
                  f"repeated after {waits} us")
    assert all(900 <= w <= 1200 for w in waits), waits
    assert await p.pop() == (DATA, 1)
    await Timer(1500, unit="us")
    assert await p.pop() == (ERR, 1)
    await source.expect(seen, 5)
    # a hard reset clears the message numbers
    await source.hard_reset()
    await Timer(100, unit="us")
    assert await p.pop() == (ERR, 2)
    await message(1, 0, caps[:1])
    await request(0, 1, 3, mismatch=1)
    await acknowledge(0)
    await Timer(1500, unit="us")
    await source.expect(seen, 5)
    assert not bus.fights

    log = [(t / 1000, level) for t, level in bus.log if t >= begin]
    path = save(f"pd{round(rate * 100)}", [(log[0][0] - 50, 0)] + log, now_us(), {"CC": 0}, 100)
    decoded = sigrok(path, "usb_power_delivery:cc1=CC:fulltext=yes", "usb_power_delivery=type:payload:warnings")
    if decoded is not None:
        requests = [line.split("(", 1)[1] for line in decoded.splitlines() if "(PDO" in line]
        assert requests[0].startswith("PDO #3: Fixed 15V) 2.5A (operating) / 2.5A (max)"), decoded
        assert len(requests) == 5 and all("PDO #1: Fixed 5V) 3A" in r and "cap_mismatch" in r for r in requests[1:])
        assert decoded.count("Bad CRC") == 1, "only the packet that the source damaged"


# ---------------------------------------------------------------- em4100: the first draw goes on

def em4100_frame(version, ident):
    """64 bits: nine 1s, ten rows of 4 bits and even parity, column parity, 0."""
    rows = [[(version << 32 | ident) >> 36 - 4 * r >> i & 1 for i in (3, 2, 1, 0)] for r in range(10)]
    columns = [sum(row[i] for row in rows) % 2 for i in range(4)]
    return [1] * 9 + sum((row + [sum(row) % 2] for row in rows), []) + columns + [0]


@cocotb.test()
@cocotb.parametrize(faster=[10, 1])
async def em4100_reader_reads_cards(dut, faster):
    """The card has no clock of its own: it counts the periods of the reader's field, 64 for each bit.
    One card at the real speed takes 2 million clocks. All other cases run ten times faster."""
    p = await start(dut)
    await load(p, "em4100_reader", FIELD=400 // faster)
    field = Edges(dut, 1)
    log = [(now_us(), 0)]

    async def card(bits):
        for bit in bits:
            for level in (1 - bit, bit):
                p.set_ui(0, level)
                log.append((now_us(), level))
                periods = 0
                while periods < 32:
                    before = int(dut.uo_out.value) & 1
                    await ValueChange(dut.uo_out)
                    periods += int(dut.uo_out.value) & 1 > before

    async def away(ms):
        p.set_ui(0, 0)
        log.append((now_us(), 0))
        await Timer(1000 * ms // faster, unit="us")

    async def answers():
        out = []
        while (token := await p.pop()) is not None:
            out.append(token)
        return out

    async def read(bits):
        """The chip's queue holds one word, so the host has to read while the card is still there."""
        got, task = [], cocotb.start_soon(card(bits))
        while not task.done():
            got += await answers()
            await Timer(200 // faster, unit="us")
        return got + await answers()

    cards = [(0x06, 0x001259E3), (0xFF, 0xFFFFFFFF), (0x00, 0x80000001)]
    want = lambda v, i: [(DATA, v), (DATA, i >> 16), (DATA, i & 0xFFFF)]
    first = em4100_frame(*cards[0])
    if faster == 1:
        assert await read(first) == want(*cards[0])
        assert all(near(b[0] - a[0], 8) for a, b in zip(field.log[1:], field.log[3:]))
        return
    assert await read(first[30:] + first + first) == want(*cards[0]) * 2     # it starts in the middle of a frame
    for one in cards:
        begin, log[:] = now_us(), [(now_us(), 0)]
        await away(3)
        assert await read(em4100_frame(*one) + [1, 1]) == want(*one)      # sigrok waits for the start of the next one
        shown = [((t - begin) * faster, level) for t, level in log]
        decoded = sigrok(save("em4100", shown, (now_us() - begin) * faster, {"DATA": 0}), "em4100:data=DATA:polarity=active-low", "em4100=tag")
        if decoded is not None:
            assert re.findall(r"Tag: (\w+)", decoded) == [f"{one[0]:02X}{one[1]:08X}"], decoded
    for wrong in (9 + 3, 9 + 4, 9 + 47, 9 + 52, 63):               # data, row parity, last row, column parity, stop bit
        bits = em4100_frame(*cards[0])
        bits[wrong] ^= 1
        await away(3)
        assert await read(bits) == [(ERR, 1)], wrong
    await away(3)
    assert await read(first[:40]) == []                                      # taken away too early
    await away(3)
    assert await read(first) == want(*cards[0])


# ---------------------------------------------------------------- sdcard_sd

def crc7(bits):
    crc = 0
    for bit in bits:
        crc = crc << 1 & 0x7F ^ (0x09 if crc >> 6 ^ bit else 0)
    return [crc >> i & 1 for i in range(6, -1, -1)]


def msb_first(value, count):
    return [value >> i & 1 for i in range(count - 1, -1, -1)]


class SDCard:
    """The command line of an SD card, from public descriptions: it samples when CLK rises and
    changes when CLK falls. `wait` is the time to an answer in clocks (N_CR, 2 to 64)."""
    CID, CSD, RCA = 0x03534453433136478012345678014C, 0x400E00325B590000EDC87F800A4040, 0xAAAA

    def __init__(self, dut, bus):
        self.dut, self.bus, self.log = dut, bus, []
        self.commands, self.rises, self.setup = [], [], []
        self.wait, self.spoil, self.busy, self.present = 2, None, 2, True
        self.app = False
        cocotb.start_soon(self._record())
        cocotb.start_soon(self._run())

    async def _record(self):
        while True:
            level = int(self.dut.uo_out.value) & 1 | self.bus.level << 1
            if not self.log or level != self.log[-1][1]:
                self.log.append((now_us(), level))
            await First(ValueChange(self.dut.uo_out), ValueChange(self.dut.uio_in))

    async def edge(self, level):
        while True:
            before = int(self.dut.uo_out.value) & 1
            await ValueChange(self.dut.uo_out)
            if (int(self.dut.uo_out.value) & 1, before) == (level, 1 - level):
                break
        if level:
            self.rises.append(now_us())
            self.setup.append(now_us() - self.bus.log[-1][0] / 1000)
        return self.bus.level

    def answer(self, index, arg):
        """(bits, True if it has a CRC of its own) or None"""
        app, self.app = self.app, False
        short = lambda number, value: [0, 0] + msb_first(number, 6) + msb_first(value, 32)
        if index == 0 or (index == 8 and arg >> 8 != 1):
            return None
        if index == 8:
            return short(8, arg & 0xFFF)
        if index == 55:
            self.app = True
            return short(55, 0x120)
        if index == 41 and app:
            self.busy -= 1
            return short(0x3F, 0x40FF8000 | (self.busy < 0) << 31) + [1] * 7
        if index in (2, 9):
            data = msb_first(self.CID if index == 2 else self.CSD, 120)
            return [0, 0] + [1] * 6 + data + crc7(data)
        return short(index, self.RCA << 16 | 0x0500 if index == 3 else 0x0900)

    async def _run(self):
        while True:
            while await self.edge(1):
                pass
            bits = [0] + [await self.edge(1) for _ in range(47)]
            assert bits[1] == bits[47] == 1 and crc7(bits[:40]) == bits[40:47], bits
            index, arg = (int("".join(map(str, part)), 2) for part in (bits[2:8], bits[8:40]))
            self.commands.append((index, arg, len(self.rises)))
            reply = self.answer(index, arg)
            if reply is None or not self.present:
                continue
            if len(reply) == 40:
                reply += crc7(reply)
            reply.append(1)
            if self.spoil is not None:
                reply[self.spoil] ^= 1
            for _ in range(self.wait):
                await self.edge(0)
            assert self.bus.chip() is None, "the controller has let go of the line"
            for bit in reply:
                self.bus.drive(bit)
                await self.edge(0)
            self.bus.drive(None)


@cocotb.test()
async def sd_card_in_its_own_mode(dut):
    p = await start(dut, uio=1)
    bus = Bus(dut)
    card = SDCard(dut, bus)
    await load(p, "sd_native_init")

    async def command(index, arg=0, kind=1):
        for word in (kind << 8 | index, arg >> 16, arg & 0xFFFF):
            await p.push(word)
        out = []
        while kind and (not out or out[-1][0] == DATA):
            token = await p.pop()
            out += [token] if token else []
            await Timer(1, unit="us")
        words = [word for tag, word in out if tag == DATA]
        if kind == 2 and words:
            return out[-1], sum(word << 16 * (8 - i) for i, word in enumerate(words))
        return out[-1:], sum(word << 32 - 16 * i for i, word in enumerate(words))

    good, field = [(EVENT, 0)], lambda value: value >> 8 & 0xFFFFFFFF
    await command(0, kind=0)
    status, value = await command(8, 0x1AA)
    assert status == good and field(value) == 0x1AA and value >> 40 == 8
    for turn in range(3):
        card.wait = (2, 33, 64)[turn]
        status, value = await command(55)
        assert status == good and field(value) == 0x120
        status, value = await command(41, 0x40FF8000, kind=5)
        assert status == good and field(value) == 0x40FF8000 | (turn == 2) << 31
    card.wait = 5
    status, value = await command(2, kind=2)
    assert status == (EVENT, 0) and value >> 8 & (1 << 120) - 1 == card.CID
    status, value = await command(3)
    assert status == good and field(value) >> 16 == card.RCA
    status, value = await command(9, card.RCA << 16, kind=2)
    assert status == (EVENT, 0) and value >> 8 & (1 << 120) - 1 == card.CSD
    status, value = await command(7, card.RCA << 16)
    assert status == good and field(value) == 0x900
    seen = [c[:2] for c in card.commands]
    ready = [(55, 0), (41, 0x40FF8000)] * 3
    assert seen == [(0, 0), (8, 0x1AA), *ready, (2, 0), (3, 0), (9, card.RCA << 16), (7, card.RCA << 16)]
    assert card.commands[0][2] >= 74 + 48, "clocks before the first command"
    last = now_us()
    for place in (3, 30, 44, 47):                                          # number, argument, CRC, end bit
        card.spoil = place
        assert (await command(13, card.RCA << 16))[0] == [(ERR, 2)], place
    card.spoil = 100
    assert (await command(2, kind=2))[0] == (ERR, 2)
    card.spoil, card.present = None, False
    assert (await command(13, card.RCA << 16))[0] == [(ERR, 1)]
    card.present = True
    assert (await command(13, card.RCA << 16))[0] == good
    periods = [b - a for a, b in zip(card.rises, card.rises[1:])]
    assert min(periods) > 2.499 and min(card.setup) > 1, "at most 400 kHz, and CMD is steady around the rising edge"
    assert not bus.fights
    shown = [x for x in card.log if x[0] <= last]
    decoded = sigrok(save("sdcard", shown, last, {"CLK": 0, "CMD": 1}, 100), "sdcard_sd:cmd=CMD:clk=CLK")
    if decoded is not None:
        sent, latest = [], {}
        for name, value in re.findall(r"-1: (Argument: 0x|CRC: 0x|A?CMD)(\w+)", decoded):
            latest[name] = value
            if name.endswith("CMD"):
                sent.append((int(value), int(latest["Argument: 0x"], 16), int(latest["CRC: 0x"], 16)))
        assert [command[:2] for command in sent] == seen
        assert [crc for *_, crc in sent[:2]] == [0x4A, 0x43], "the CRCs of CMD0 and CMD8 that every host uses"
        assert len(re.findall(r"Reply: R", decoded)) >= 8


# ---------------------------------------------------------------- iso7816 (second pool)

class SmartCard:
    """The card side of ISO 7816-3 with T=0, from public descriptions. It measures time in periods of its CLK, 372 a bit,
    and knows only what its three contacts show. `atr` is what the reader must get, in either coding."""
    BIT = 372

    def __init__(self, dut, bus, atr, inverse=False, spoil=(), refuse=()):
        self.dut, self.bus, self.inverse, self.spoil, self.refuse = dut, bus, inverse, list(spoil), list(refuse)
        self.atr, self.received, self.errors, self.sent_at, self.got_at = atr, [], [], [], []
        self.period = None
        cocotb.start_soon(self._run())

    def pins(self):
        return int(self.dut.uo_out.value)

    async def clocks(self, count):
        await Timer(round(count * self.period), unit="ns")

    def bits(self, byte):
        if self.inverse:
            levels = [1 - (byte >> 7 - i & 1) for i in range(8)]
            return levels + [(sum(levels) + 1) % 2]
        levels = [byte >> i & 1 for i in range(8)]
        return levels + [sum(levels) % 2]

    async def send(self, byte):
        """One character, again and again until the reader does not signal an error"""
        while True:
            bits = self.bits(byte)
            if self.spoil and self.spoil[0] == len(self.sent_at):
                self.spoil.pop(0)
                bits[4] ^= 1
            self.sent_at.append(now_us())
            for bit in (0, *bits):
                self.bus.drive(None if bit else 0)
                await self.clocks(self.BIT)
            self.bus.drive(None)
            await self.clocks(self.BIT)                                     # 11 bit times after the start
            if self.bus.level:
                await self.clocks(self.BIT)
                return
            low = now_us()
            while not self.bus.level:
                await self.clocks(4)
            start = self.sent_at[-1]
            begin = next(t / 1000 for t, level in reversed(self.bus.log[:-1]) if level == 0)
            self.errors.append(((begin - start) / self.bit_us, (self.bus.log[-1][0] / 1000 - begin) / self.bit_us))
            assert low > begin
            await self.clocks(2 * self.BIT)

    async def receive(self):
        while self.bus.level:
            await self.clocks(4)
        start = now_us()
        levels = []
        await self.clocks(self.BIT / 2)
        for _ in range(10):
            levels.append(self.bus.level)
            await self.clocks(self.BIT)
        assert levels[0] == 0 and self.bus.level == 1                       # now 10.5 bit times
        data = levels[1:9]
        byte = sum((1 - b) << 7 - i for i, b in enumerate(data)) if self.inverse else sum(b << i for i, b in enumerate(data))
        assert levels[1:] == self.bits(byte), "parity"
        self.got_at.append(start)
        if self.refuse and self.refuse[0] == len(self.got_at) - 1:
            self.refuse.pop(0)
            self.bus.drive(0)
            await self.clocks(1.5 * self.BIT)
            self.bus.drive(None)
            return await self.receive()
        self.received.append(byte)
        return byte

    async def _run(self):
        while not self.pins() & 1:
            await ValueChange(self.dut.uo_out)
        first = now_us()
        edges = 1
        while not self.pins() & 2:
            before = self.pins() & 1
            await ValueChange(self.dut.uo_out)
            edges += self.pins() & 1 and not before
        self.before_reset = edges
        self.period = (now_us() - first) * 1000 / (edges - 0.5)
        self.bit_us = self.BIT * self.period / 1000
        await self.clocks(5000)                                              # 400 to 40,000 are allowed
        for byte in self.atr:
            await self.send(byte)
        header = [await self.receive() for _ in range(5)]
        await self.clocks(16 * self.BIT)
        if header[1] == 0xA4:                                                # SELECT: ask for the two bytes, then 90 00
            await self.send(0xA4)
            self.name = [await self.receive(), await self.receive()]
            await self.clocks(16 * self.BIT)
            await self.send(0x90)
            await self.send(0x00)


DIRECT = [0x3B, 0x65, 0x00, 0x00, 0x9C, 0x02, 0x02, 0x01, 0x02]
INVERSE = [0x3F, 0x65, 0x25, 0x08, 0x36, 0x04, 0x6C, 0x90, 0x00]


@cocotb.test()
@cocotb.parametrize(kind=["direct", "inverse", "errors", "inverse_errors", "refused"])
async def smart_card(dut, kind):
    p = await start(dut, uio=1)
    bus = Bus(dut)
    inverse = "inverse" in kind
    atr = INVERSE if inverse else DIRECT
    spoil, refuse = ((1, 4, 5), (0, 2, 3)) if "errors" in kind else ((), (1, 2, 3, 4) if kind == "refused" else ())
    card = SmartCard(dut, bus, atr, inverse, spoil, refuse)
    await load(p, "iso7816_reader")
    await p.push(0, EVENT)

    async def take(count):
        out = []
        while len(out) < count:
            token = await p.pop()
            out += [token] if token else []
            await Timer(20, unit="us")
        return out

    assert await take(len(atr)) == [(DATA, byte) for byte in atr]
    assert card.before_reset >= 400 and abs(1000 / card.period - 50 / 14) < 0.01
    results = []
    for byte in (0xA0, 0xA4, 0x00, 0x00, 0x02):
        await p.push(byte)
        results += await take(1)
        if results[-1][0] == ERR:
            break
    if kind == "refused":
        assert results == [(EVENT, 0), (ERR, 1)] and card.received == [0xA0] and len(card.got_at) == 5
    else:
        assert results == [(EVENT, 0)] * 5
        assert await take(1) == [(DATA, 0xA4)]
        for byte in (0x3F, 0x00):
            await p.push(byte)
            assert await take(1) == [(EVENT, 0)]
        assert await take(2) == [(DATA, 0x90), (DATA, 0x00)]
        assert card.received == [0xA0, 0xA4, 0x00, 0x00, 0x02, 0x3F, 0x00]
        assert len(card.errors) == len(spoil) and len(card.got_at) == 7 + len(refuse)
        assert len(card.sent_at) == len(atr) + 3 + len(spoil)
    for begins, lasts in card.errors:
        assert 10.3 <= begins <= 10.7 and 1 <= lasts <= 2, (begins, lasts)
    gaps = [(b - a) / card.bit_us for a, b in zip(card.got_at, card.got_at[1:])]
    assert min(gaps) >= 12 and (card.got_at[0] - card.sent_at[len(atr) + len(spoil) - 1 if kind != "refused" else -1]) / card.bit_us >= 16


# ---------------------------------------------------------------- rmii (second pool)

@cocotb.test()
async def rmii_frames_at_100_mbit(dut):
    """The PHY takes TXD0, TXD1 and TX_EN at every rising edge of the 50 MHz clock that the chip runs on."""
    p = await start(dut)
    await load(p, "rmii_tx")
    frames, bits, gaps, idle = [], [], [], 0

    async def phy():
        nonlocal bits, idle
        while True:
            await RisingEdge(dut.clk)
            pins = int(dut.uo_out.value)                                     # what was there before the edge
            if pins & 4:
                if not bits:
                    gaps.append(idle)
                bits += [pins & 1, pins >> 1 & 1]
                idle = 0
            else:
                assert pins & 3 == 0, "data without TX_EN"
                idle += 1
                if bits:
                    frames.append(bits)
                    bits = []

    cocotb.start_soon(phy())

    async def send(body):
        for byte in body:
            await p.push(byte)
        await p.push(0, EVENT)
        while (token := await p.pop()) is None:
            await Timer(5, unit="us")
        await Timer(10, unit="us")
        return token

    rng = random.Random(100)
    address = bytes.fromhex("ffffffffffff 020000000001 88b5")
    bodies = [address + bytes(rng.randrange(256) for _ in range(46)), address + b"100 Mbit/s", bytes(60), b"\xff" * 60,
              address + bytes(rng.randrange(256) for _ in range(45))]
    for body in bodies:
        assert await send(body) == (DATA, 64)
    assert await send(address + bytes(47)) == (ERR, 1) and await send(address + bytes(300)) == (ERR, 1)
    assert await send(bodies[0]) == (DATA, 64)
    assert len(frames) == 6, "nothing goes out for a frame that is too long"
    for got, body in zip(frames, [*bodies, bodies[0]]):
        assert len(got) == 72 * 8, "one frame is 288 clocks"
        data = bytes(sum(bit << i for i, bit in enumerate(got[at:at + 8])) for at in range(0, len(got), 8))
        body = body.ljust(60, b"\0")
        assert data == b"\x55" * 7 + b"\xd5" + body + zlib.crc32(body).to_bytes(4, "little")
    assert min(gaps[1:]) >= 48, "96 bit times between frames"
