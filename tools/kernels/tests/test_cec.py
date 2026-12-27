"""programs/hdmi_cec.trw on the model against a reference TV written from the HDMI specification.

One microsecond is 1 clock here instead of 50, so that a frame of 100 ms takes seconds to simulate. The chip-level
test is test_internal/chip/test_cec.py.
"""

from host.cec import (GIVE_NAME, GIVE_POWER, GIVE_VENDOR, IMAGE_ON, NAME, POWER, PRESS, STANDBY, VENDOR, VOLUME_UP, Remote,
                      Wire, explain, quiet, words)
from kernels import load_program
from protomodels.cec import CecDevice
from tripsim import Chip
from tripsim.isa import TAG_CTRL, TAG_DATA

US = 1


def answer(frame):
    if frame[1:] == bytes([GIVE_VENDOR]):
        return [bytes([0x0F, VENDOR, 0x00, 0xE0, 0x91])]
    if frame[1:] == bytes([GIVE_POWER]):
        return [bytes([frame[0] >> 4, POWER, 0])]


class Bench:
    def __init__(self, *devices, addr=4):
        self.chip, self.devices = Chip(), devices
        self.chip.settle_inputs(uio=0xFF)
        load_program(self.chip, "hdmi_cec", TICK=US, ADDR=addr)
        self.wire, self.frames, self.falls = Wire(), [], []
        self.t, self._bus = 0, 1

    def send(self, *frames, bits=7):
        for frame in frames:
            self.chip.host_push(quiet(bits, US), TAG_CTRL)
            for word in words(bytes(frame)):
                self.chip.host_push(word, TAG_DATA)

    def run(self, ms, until=None):
        chip = self.chip
        for _ in range(int(ms * 1000 * US)):
            _, out, oe = chip.outputs()
            bus = int(not (oe & 1 and not out & 1) and all(d.drive for d in self.devices))
            chip.uio_in = 0xFE | bus
            chip.step()
            for device in self.devices:
                device.step(bus)
            if self._bus and not bus:
                self.falls.append(self.t / US)
            self._bus, self.t = bus, self.t + 1
            while chip.host_out:
                frame = self.wire.take(*chip.host_out.popleft())
                if frame:
                    self.frames.append(frame)
            if until and until():
                return
        assert until is None, "it did not happen in time"

    def check(self, *devices):
        for device in devices or self.devices:
            assert not device.errors, device.errors
        assert not any(self.chip.pins[0].flags.values()), self.chip.pins[0].flags


def test_command_is_confirmed():
    tv = CecDevice(0, US)
    b = Bench(tv)
    b.send([0x40, IMAGE_ON])
    b.run(90, lambda: b.frames)
    b.run(4)
    assert b.frames == [(b"\x40\x04", True, True)] and tv.frames == [(b"\x40\x04", [0, 0])]
    assert b.falls[0] >= 7 * 2400
    b.check()


def test_question_and_answer():
    tv = CecDevice(0, US, answer)
    b = Bench(tv)
    b.send([0x40, GIVE_VENDOR])
    b.run(260, lambda: len(b.frames) == 2)
    assert b.frames == [(b"\x40\x8c", True, True), (b"\x0f\x87\x00\xe0\x91", True, True)]
    assert explain(b.frames[1][0]) == "I am made by LG"
    b.run(4)
    assert tv.sent == [(b"\x0f\x87\x00\xe0\x91", "ok")]
    b.check()


def test_we_confirm_what_is_for_us():
    tv = CecDevice(0, US)
    b = Bench(tv)
    tv.queue += [bytes([0x04, PRESS, VOLUME_UP]), bytes([0x05, STANDBY]), bytes([0x04])]
    b.run(330, lambda: len(tv.sent) == 3)
    assert [result for _, result in tv.sent] == ["ok", "nack", "ok"]
    assert b.frames[0] == (b"\x04\x44\x41", True, True) and explain(b.frames[0][0]) == "button: volume up"
    b.check()


def test_nobody_answers():
    """The frame stops after the first block, and the next one still goes out. ADDR 16 confirms nothing."""
    b = Bench(CecDevice(5, US))
    b.send([0x40, STANDBY], [0x45, STANDBY], [0x44])
    b.run(300, lambda: len(b.falls) >= 11 + 21 + 11)
    b.run(4)
    assert b.falls and b.devices[0].frames == [(b"\x45\x36", [0, 0]), (b"\x44", [1])]
    assert b.frames == [(b"\x40", False, False), (b"\x45\x36", True, True), (b"\x44", False, True)]
    b.check()


def test_message_to_everyone():
    tv = CecDevice(0, US)
    b = Bench(tv, addr=16)
    b.send([0x4F, NAME, 0x54])
    b.run(110, lambda: b.frames)
    b.run(4)
    assert b.frames == [(b"\x4f\x47\x54", True, True)] and tv.frames == [(b"\x4f\x47\x54", [1, 1, 1])]
    b.check()


def test_the_tv_wins_when_both_start():
    """The TV has the lower address. We must let go at the first different bit and leave its message whole."""
    alone = Bench()                                         # when we start. It depends on how often a lane may act
    alone.send([0x4F, NAME, 0x54])
    alone.run(20, lambda: alone.falls)
    tv = CecDevice(0, US)
    b = Bench(tv)
    tv._gap = (alone.falls[0] - 10) / 2400                  # just before us, too late for us to see it
    tv._fall = 0
    b.send([0x4F, NAME, 0x54])
    tv.queue.append(bytes([0x04, PRESS, 0x01]))
    b.run(20)
    b.run(110, lambda: tv.sent)
    assert tv.sent == [(b"\x04\x44\x01", "ok")]
    b.run(3)
    assert b.frames == [(b"\x04\x44\x01", True, True)]
    b.send([0x40, IMAGE_ON])                                # the rest of our stopped frame is gone, and we still work
    b.run(90, lambda: len(b.frames) == 2)
    assert b.frames[1] == (b"\x40\x04", True, True)


def test_we_wait_for_a_quiet_wire():
    tv = CecDevice(0, US)
    b = Bench(tv)
    tv.queue.append(bytes([0x0F, STANDBY]))
    b.run(20)
    b.send([0x40, IMAGE_ON], bits=5)
    b.run(150, lambda: len(b.frames) == 2)
    b.run(4)
    assert b.frames == [(b"\x0f\x36", True, True), (b"\x40\x04", True, True)]
    first = 1 + 20                                          # falls of the TV's frame: start bit and 20 bits
    assert 5 * 2400 <= b.falls[first] - b.falls[first - 1] < 7 * 2400
    b.check()


class Clocked:
    """A board for host.cec.Remote: the model runs while the host waits, and its time is the host's time."""

    def __init__(self, tv):
        self.bench = Bench(tv)

    def push(self, data, tag):
        self.bench.chip.host_push(data, tag)

    def pop(self):
        out = self.bench.chip.host_out
        return out.popleft() if out else None

    def wait(self):
        bench, chip, tv = self.bench, self.bench.chip, self.bench.devices[0]
        for _ in range(1000 * US):
            _, out, oe = chip.outputs()
            bus = int(not (oe & 1 and not out & 1) and tv.drive)
            chip.uio_in = 0xFE | bus
            chip.step()
            tv.step(bus)
            bench.t += 1

    def clock(self):
        return self.bench.t / US / 1e6


def test_a_conversation():
    """The host side on top of the firmware: a TV asks for our name in the middle of a key press."""
    log, tv = [], CecDevice(0, US, lambda frame: [bytes([0x04, GIVE_NAME])] if frame[1] == PRESS else None)
    board = Clocked(tv)
    remote = Remote(board, tick=US, log=log.append, clock=board.clock, wait=board.wait)
    remote.met = True
    remote.press(VOLUME_UP)
    while len(tv.frames) < 4:
        remote.work()
        board.wait()
        assert board.clock() < 0.8, log
    texts = [(entry["ours"], entry["text"], entry["confirmed"]) for entry in log]
    assert (True, "button: volume up", True) == texts[0] and (False, "what is your name?", True) in texts
    assert [bytes(f) for f, _ in tv.frames] in (
        [b"\x40\x44\x41", b"\x04\x46", b"\x40\x45", b"\x40\x47TRIPWIRE"],
        [b"\x40\x44\x41", b"\x40\x45", b"\x04\x46", b"\x40\x47TRIPWIRE"])
    assert not tv.errors
