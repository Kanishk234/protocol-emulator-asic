"""tools/host/volume.py against programs/volume_control.trw on the model of the chip, with a reference audio chip on I2C."""

import pytest

from host import volume
from host.audio_codec import ADDRESS
from host.volume import Control, Remote, random_keys, register
from kernels.tests.test_volume_control import BIT, HALF, Bench, Broken
from protomodels.audio_chip import AudioChip
from protomodels.uart import encode


@pytest.fixture(autouse=True)
def restore_time(monkeypatch):
    monkeypatch.setattr(volume, "monotonic", volume.monotonic)


class Board:
    """The parts of pynq_z2.Board that the running demo uses: the UART and SPI partners and the reports."""

    def __init__(self, chip=None):
        self.bench = Bench(chip, START=register(-30), MAX=register(-20))
        self.uart = self.spi = self
        volume.monotonic = self.now                             # the model's time, not the clock on the wall
        self.clocks = 0

    def now(self):
        return self.clocks / 50e6

    def step(self, count=1):
        for _ in range(count):
            self.bench.step()
        self.clocks += count

    def send(self, keys):
        self.bench.t, self.bench.line = 0, encode(keys, BIT)

    def select(self):
        self.bench.cs = 0

    def release(self):
        self.bench.cs = 1
        self.step(2 * HALF)

    def pop(self):
        for _ in range(200):
            self.step()
            self.bench.wanted = 0                               # the clocks come from clock()
        return (3, self.bench.reports.pop(0)) if self.bench.reports else None

    def clock(self, data):
        assert len(data) == 2 and not self.bench.bits
        self.bench.wanted, before = 1, len(self.bench.words)
        while len(self.bench.words) == before:
            self.step()
        return self.bench.words[-1].to_bytes(2, "big")


def test_keys_and_counts():
    remote = Remote(Board())
    remote.press(b"+")
    assert remote.bar == register(-28) and remote.count == dict(uart=1, i2c=11, spi=2)
    remote.press(b"--x-")
    assert remote.bar == register(-34)
    assert remote.board.bench.audio.registers == {0x4023: register(-34), 0x4024: register(-34)}


def test_random_keys_overlap():
    remote = Remote(Board())
    random_keys(remote, 64)
    assert remote.count["uart"] == 64 and remote.shared > 5 and remote.count["spi"] == 2 * remote.rounds
    assert remote.bar == remote.value


def test_an_audio_chip_that_does_not_keep_the_volume_is_found():
    with pytest.raises(AssertionError, match="did not confirm"):
        Remote(Board(Broken())).press(b"+")
    with pytest.raises(AssertionError, match="did not confirm"):
        Remote(Board(AudioChip(ADDRESS - 1))).press(b"+")


def test_a_lost_key_a_wrong_key_and_a_wrong_word_are_found():
    board = Board()
    board.send = lambda keys: Board.send(board, keys[:-1])
    with pytest.raises(AssertionError, match="1 of 2 keys arrived"):
        Remote(board).press(b"++", timeout=0.005)
    board = Board()
    board.send = lambda keys: Board.send(board, b"-")
    with pytest.raises(AssertionError, match="a wrong key"):
        Remote(board).press(b"+")
    board = Board()
    board.clock = lambda data: bytes([1, Board.clock(board, data)[1] ^ 4])
    with pytest.raises(AssertionError, match="SPI: got key 1"):
        Remote(board).press(b"+")


def test_level_limits():
    for level, limit in ((-10, -20), (-60, -20), (5, 5)):
        with pytest.raises(ValueError):
            Remote(None, level, limit)


def test_the_page_thread(monkeypatch):
    remote = Remote(Board())
    monkeypatch.setattr(remote, "open", lambda: None)
    monkeypatch.setattr(remote, "close", lambda: None)
    control = Control(remote)
    control.type("+++")
    control.thread.start()
    while control.news(0)["uart"] < 3:
        assert control.error is None
    control.running = False
    control.thread.join(10)
    news = control.news(0)
    assert news["level"] == -24 and news["spi"] >= 2 and 0 < news["part"] < 1 and volume.PAGE
