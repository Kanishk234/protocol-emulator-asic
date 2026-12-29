"""tools/host/volume_monitor.py against programs/volume_monitor.trw on the model of the chip, with a PC that reads it."""

import pytest

from host import volume_monitor
from host.edid import edid
from host.volume_monitor import Control, Remote, register
from kernels.tests.test_volume_monitor import BIT, Bench
from protomodels.i2c import I2CController
from protomodels.uart import encode


class Board:
    """The parts of pynq_z2.Board that the running demo uses."""

    def __init__(self, pc=True):
        self.uart, self.has_pc, self.plugs, self.got = self, pc, [], None
        self.clear = lambda: None

    def connect(self, partner=None):
        self.partner = partner

    def load(self, _):
        self.bench = Bench(START=register(-30), MAX=register(-20))
        volume_monitor.monotonic = lambda: self.bench.now / 50e6            # the model's time, not the clock on the wall

    def send(self, keys):
        self.bench.line, self.bench.t = encode(keys, BIT), 0

    def plug_monitor(self, there=True):
        self.plugs.append(there)
        if there and self.has_pc:
            self.bench.pc = I2CController(500)
            self.bench.pc.write(0x50, [72])
            self.bench.pc.read(0x50, 56)

    def pop(self):
        for _ in range(200):
            self.bench.step()
        if self.bench.pc and self.bench.pc.done():
            self.got = [entry[1] for entry in self.bench.pc.log if entry[0] == "R"]
            self.bench.pc = None
        return (3, self.bench.reports.pop(0)) if self.bench.reports else None


@pytest.fixture(autouse=True)
def time(monkeypatch):
    monkeypatch.setattr(volume_monitor, "monotonic", volume_monitor.monotonic)
    monkeypatch.setattr(volume_monitor, "UNPLUGGED", 0)
    monkeypatch.setattr(volume_monitor, "sleep", lambda _: None)


def remote(**options):
    made = Remote(Board(**options))
    made.open("uart+i2c")                                       # any partner without the settings of the audio chip
    return made


def test_keys_then_a_pc_that_reads_the_name():
    demo = remote()
    demo.press(b"+-++x")
    assert demo.name() == "VOLUME 15" and demo.count == dict(uart=5, spi=12, i2c=0)
    assert demo.replug() and demo.board.plugs == [False, True]
    demo.settle()
    demo.poll()
    assert demo.board.got == edid("VOLUME 15", "TRIPWIRE")[72:] and demo.count["i2c"] == 1
    assert demo.count["uart"] > 5 and demo.name() == "VOLUME 15"


def test_no_pc(monkeypatch):
    monkeypatch.setattr(volume_monitor, "READING", 0.004)
    assert not remote(pc=False).replug()


def test_lost_and_wrong_keys_are_found():
    demo = remote()
    demo.board.send = lambda keys: Board.send(demo.board, keys[:-1])
    with pytest.raises(AssertionError, match="2 reports did not come"):
        demo.send(b"++")
        demo.settle(0.002)
    demo = remote()
    demo.board.send = lambda keys: Board.send(demo.board, b"-")
    with pytest.raises(AssertionError, match="reported 0x002d, expected 0x2b"):
        demo.press(b"+")


def test_level_limits():
    for level, limit in ((-10, -20), (-57, -20), (5, 5)):
        with pytest.raises(ValueError):
            Remote(None, level, limit)


def test_the_page_thread(monkeypatch):
    demo = remote()
    monkeypatch.setattr(demo, "open", lambda: None)
    monkeypatch.setattr(demo, "close", lambda: None)
    monkeypatch.setattr(volume_monitor, "QUIET", 0)
    control, number = Control(demo), 0
    control.type("++")
    control.thread.start()
    while "has read VOLUME 15" not in (news := control.news(number))["note"]:
        assert news["error"] is None
        number = news["next"]
    control.running = False
    control.thread.join(10)
    assert news["name"] == "VOLUME 15" and news["i2c"] >= 1
