"""Exercise initialization over chip pads against a scripted SD v2 peer."""

from functools import partial

import pytest

from host.sd_spi_init import Command, exchange_window, initialize_sd_spi
from kernels import load_program
from test_more_serial_peripherals import byte_bits, selected_transfers
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT

PACKETS = {
    Command.CMD0: bytes.fromhex("400000000095"),
    Command.CMD8: bytes.fromhex("48000001aa87"),
    Command.CMD55: bytes.fromhex("770000000065"),
    Command.ACMD41: bytes.fromhex("694000000077"),
    Command.CMD58: bytes.fromhex("7a00000000fd"),
}


class Card:
    def __init__(self, script):
        self.chip = Chip(lanes=2, host_fifo_depth=1)
        load_program(self.chip, "sd_spi_init")
        self.script = iter(script)

    def exchange(self, command):
        expected, delay, response = next(self.script)
        assert command == expected
        window = (bytes([0xFF]) * delay + bytes(response)).ljust(14, b"\xff")
        self.chip.host_push(command, tag=TAG_EVENT)
        command_response = bytes([0xFF]) * 6 + window
        frames, idle = selected_transfers(
            self.chip, [byte_bits(command_response)], clocks=51_000 if command == Command.CMD0 else 35_000
        )
        assert frames == [byte_bits(PACKETS[command] + b"\xff" * 14)]
        assert idle == [1] * (88 if command == Command.CMD0 else 8)
        result = bytearray()
        for _ in range(7):
            tag, word = self.chip.host_out.popleft()
            assert tag == TAG_DATA
            result.extend(word.to_bytes(2, "big"))
            self.chip.run_for(100)
        assert not self.chip.host_out
        assert bytes(result) == window
        return result


def test_sd_spi_v2_initialization_delayed_r7_and_busy_then_ready():
    card = Card([
        (Command.CMD0, 2, [1]),
        (Command.CMD8, 8, [1, 0, 0, 1, 0xAA]),
        (Command.CMD55, 1, [1]),
        (Command.ACMD41, 0, [1]),
        (Command.CMD55, 3, [1]),
        (Command.ACMD41, 5, [0]),
        (Command.CMD58, 8, [0, 0xC0, 0xFF, 0x80, 0]),
    ])
    pauses = []
    assert initialize_sd_spi(card.exchange, wait=pauses.append) == (0xC0FF8000, True)
    assert pauses == [0.01]
    assert next(card.script, None) is None


@pytest.mark.parametrize("case,error,match", [
    ("echo", ValueError, "check pattern"),
    ("no_card", TimeoutError, "CMD0: no R1"),
    ("busy", TimeoutError, "ACMD41: card stayed idle"),
    ("bad_ocr", ValueError, "excludes"),
])
def test_sd_spi_bad_responses_and_retry_limit(case, error, match):
    script = [(Command.CMD0, 0, [1]), (Command.CMD8, 1, [1, 0, 0, 1, 0xAA])]
    if case == "no_card":
        script = [(Command.CMD0, 0, [])]
    elif case == "echo":
        script[1] = (Command.CMD8, 0, [1, 0, 0, 1, 0xA5])
    elif case == "busy":
        script += [(Command.CMD55, 0, [1]), (Command.ACMD41, 0, [1])] * 2
    else:
        script += [(Command.CMD55, 0, [1]), (Command.ACMD41, 0, [0]),
                   (Command.CMD58, 0, [0, 0x80, 0, 0, 0])]
    card = Card(script)
    with pytest.raises(error, match=match):
        initialize_sd_spi(card.exchange, max_attempts=2, wait=lambda _: None)
    assert next(card.script, None) is None


def test_sd_spi_host_adapter_reads_all_words_in_wire_order():
    class Host:
        def __init__(self):
            self.words = iter(range(0x0102, 0x0D0F, 0x0202))

        def push(self, command, tag):
            assert (command, tag) == (Command.CMD0, TAG_EVENT)
            return True

        def pop(self):
            return TAG_DATA, next(self.words)

    assert partial(exchange_window, Host())(Command.CMD0) == bytes(range(1, 15))


def test_sd_v2_standard_capacity_uses_byte_addressing():
    commands = iter([
        (Command.CMD0, b"\x01"),
        (Command.CMD8, b"\x01\x00\x00\x01\xaa"),
        (Command.CMD55, b"\x01"),
        (Command.ACMD41, b"\x00"),
        (Command.CMD58, b"\x00\x80\xff\x80\x00"),
    ])

    def exchange(command):
        expected, response = next(commands)
        assert command == expected
        return response.ljust(14, b"\xff")

    assert initialize_sd_spi(exchange) == (0x80FF8000, False)
    assert next(commands, None) is None
