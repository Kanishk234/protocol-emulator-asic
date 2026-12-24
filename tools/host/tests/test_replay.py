"""The replay driver against a register model of the player and its DMA."""

import gzip

from host.replay import ACTUAL, CLOCKS, COMPARED, CTRL, DMA_CR, ERRORS, EXPECTED, FIRST, STATUS, Player, run_all


class Buffer(bytearray):
    physical_address = 0x1000

    def flush(self):
        pass

    def freebuffer(self):
        pass


class Registers:
    def __init__(self, **values):
        self.values, self.control = values, 0

    def write(self, offset, value):
        if offset == CTRL:
            self.control = value

    def read(self, offset):
        return self.values.get(offset, 0)


class Dma(Registers):
    def read(self, offset):
        return 0 if offset == DMA_CR else 1


class FakeBoard:
    def connect(self):
        pass


def play(tmp_path, clocks=(3, 5), **values):
    words = b"".join((count << 43 | 1 << 41).to_bytes(8, "little") for count in clocks)
    (tmp_path / "a.uart.rpl.gz").write_bytes(gzip.compress(words))
    regs = Registers(**{})
    regs.values = {STATUS: 1024 << 16 | 2, CLOCKS: 8, COMPARED: 7, **{globals()[k]: v for k, v in values.items()}}
    player = Player(FakeBoard(), regs, Dma(), Buffer)
    result = player.check(tmp_path / "a.uart.rpl.gz")
    assert regs.control == 0
    assert run_all(player, tmp_path) == result[0]
    return result


def test_results(tmp_path):
    assert play(tmp_path) == (True, "a.uart: 7 clocks identical on all 24 output signals")
    assert play(tmp_path, STATUS=1024 << 16 | 4) == (False, "a.uart: stopped after 8 of 8 clocks")
    assert play(tmp_path, CLOCKS=6) == (False, "a.uart: stopped after 6 of 8 clocks")
    passed, message = play(tmp_path, ERRORS=2, FIRST=4, EXPECTED=0x010001, ACTUAL=0x000000)
    assert not passed and message.endswith("2 clocks differ, first at 4 on uo0, uio_oe0")
    assert not run_all(None, tmp_path, match="nothing")
