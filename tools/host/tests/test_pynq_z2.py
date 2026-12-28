"""PYNQ-Z2 transport against a register model of AXI Quad SPI, AXI GPIO and the chip's SPI framing."""

import math
import pathlib
import wave

import pytest

import tripc
from host import RegisterModel, audio_sound, load_sequence
from host.host import HM
from host.pynq_z2 import (CR, CR_BASE, CR_INHIBIT, DRR, DTR, FIFO, GPIO_CONTROL, GPIO_STATUS, SR, SRR, SSR,
                          Board, HostStream, QuadSpi)

PROGRAMS = pathlib.Path(__file__).resolve().parents[3] / "programs"


class Chip:
    """Write framing into a RegisterModel; reads return the ID words or stored values."""

    def __init__(self):
        self.model, self.frames, self.resets = RegisterModel(), [], 0
        self.model.mem.update({0xFE: 0x0102, 0xFF: 0x7157})

    def byte(self, frame, value):
        frame.append(value)
        index = len(frame) - 1
        if not frame[0] & 0x80 and index >= 4:
            address = (frame[1] << 8 | frame[2]) + (index - 4) // 2
            return self.model.mem.get(address, 0) >> (0 if index % 2 else 8) & 0xFF
        return 0

    def end(self, frame):
        self.frames.append(bytes(frame))
        if frame[0] & 0x80 and len(frame) > 4:
            words = [frame[i] << 8 | frame[i + 1] for i in range(3, len(frame) - 1, 2)]
            self.model.write(frame[1] << 8 | frame[2], words)


class SpiRegs:
    def __init__(self, chip, stuck=False):
        self.chip, self.stuck, self.tx, self.rx, self.cr, self.frame = chip, stuck, [], [], CR_INHIBIT, None

    def write(self, offset, value):
        if offset == DTR:
            assert len(self.tx) < FIFO, "transmit FIFO overflow"
            self.tx.append(value)
        elif offset == CR:
            if value & 1 << 5:
                self.tx = []
            if value & 1 << 6:
                self.rx = []
            self.cr = value & ~(3 << 5)
        elif offset == SSR:
            if value == 0:
                self.frame = []
            elif self.frame:
                self.chip.end(self.frame)
                self.frame = None
        else:
            assert (offset, value) == (SRR, 0xA)
        if not self.cr & CR_INHIBIT and not self.stuck:
            assert self.cr == CR_BASE and self.frame is not None
            self.rx += [self.chip.byte(self.frame, byte) for byte in self.tx]
            self.tx = []
            assert len(self.rx) <= FIFO, "receive FIFO overflow"

    def read(self, offset):
        if offset == SR:
            return int(not self.rx)
        assert offset == DRR and self.rx
        return self.rx.pop(0)


class GpioRegs:
    def __init__(self, chip, button=False):
        self.chip, self.button, self.run = chip, button, 0

    def write(self, offset, value):
        assert offset == GPIO_CONTROL
        self.chip.resets += self.run and not value & 1
        self.run, self.control = value & 1, value

    def read(self, offset):
        assert offset == GPIO_STATUS
        return (self.run and not self.button) << 1


class StreamRegs:
    """host_stream registers with the chip looping HOST_IN back to HOST_OUT."""

    def __init__(self):
        self.active, self.full, self.rx = 0, 0, []

    def write(self, offset, value):
        if offset == HostStream.CTRL:
            self.active = value & 1
            if value & 2:
                assert not self.active
                self.rx = []
        else:
            assert offset == HostStream.TX and not self.full
            self.rx.append(1 << 31 | value)

    def read(self, offset):
        if offset == HostStream.STATUS:
            return len(self.rx) << 16 | (not self.full) << 2 | self.full << 1 | self.active
        assert offset == HostStream.RX
        return self.rx.pop(0) if self.rx else 0


def make(**gpio):
    chip = Chip()
    return chip, Board(SpiRegs(chip), GpioRegs(chip, **gpio), StreamRegs())


@pytest.mark.parametrize("size", [1, FIFO - 1, FIFO, FIFO + 1, 3 * FIFO + 7])
def test_one_transaction_across_fifo_loads(size):
    chip = Chip()
    data = bytes([0x80] + [i * 7 & 0xFF for i in range(1, size)])
    assert len(QuadSpi(SpiRegs(chip))(data)) == size
    assert chip.frames == [data]


@pytest.mark.parametrize("name", ["uart", "w25q_jedec_id", "spi_target", "i2c_controller",
                                  "i2c_target_eeprom_guard", "uart_bridge_capture"])
def test_load_resets_then_writes_the_whole_image(name):
    chip, board = make()
    image, _ = tripc.compile_file(PROGRAMS / f"{name}.trw", {})
    before = chip.resets
    board.load(image)
    assert chip.resets == before + 1
    expected = RegisterModel()
    for address, words in load_sequence(image):
        expected.write(address, words)
    assert {a: w for a, w in chip.model.mem.items() if a not in (0xFE, 0xFF, HM["irq_en"])} == expected.mem
    assert chip.model.mem[HM["irq_en"]] == 1 << 8
    assert chip.model.run == expected.run


def test_faults_are_reported():
    chip = Chip()
    with pytest.raises(TimeoutError):
        QuadSpi(SpiRegs(chip, stuck=True), timeout=0.01)(b"\0")
    with pytest.raises(RuntimeError, match="reset"):
        Board(SpiRegs(chip), GpioRegs(chip, button=True), StreamRegs())
    chip.model.mem[0xFF] = 0xFFFF
    with pytest.raises(RuntimeError, match="wrong chip ID"):
        Board(SpiRegs(chip), GpioRegs(chip), StreamRegs())


def test_stream_and_register_access_share_the_port():
    chip, board = make()
    image, _ = tripc.compile_file(PROGRAMS / "uart.trw", {})
    board.load(image)
    assert board.fifo.regs.active
    assert board.stream([1, 2, 0xFFFF], 3, tag=2) == [(2, 1), (2, 2), (2, 0xFFFF)]
    assert board.ident() == [0x0102, 0x7157] and board.fifo.regs.active     # paused, then resumed
    assert board.collect(1, timeout=0.01) == []
    board.push(5)
    board.reset()
    assert not board.fifo.regs.active and board.pop() is None


def test_a_stalled_chip_is_reported():
    _, board = make()
    board.fifo.regs.full = 1
    with pytest.raises(TimeoutError, match="stopped taking"):
        board.stream([1], 0, idle=0.01)


def test_connect_sets_the_control_byte_and_holds_reset():
    _, board = make()
    board.connect("i2c", stretch=True, memory=True)
    assert board.gpio.control == 0b11010010
    board.reset()
    assert board.gpio.control == 0b11010011
    board.connect("spi_device", inside=False)
    assert board.gpio.control == 0b01100
    with pytest.raises(RuntimeError, match="monitor"):
        board.plug_monitor()
    board.connect("monitor")
    board.reset()
    assert board.gpio.control == 0b11011
    board.plug_monitor()
    assert board.gpio.control == 0b111011
    board.plug_monitor(False)
    assert board.gpio.control == 0b11011
    board.connect("tv")
    assert board.gpio.control == 0b1011010
    with pytest.raises(RuntimeError, match="monitor"):
        board.plug_monitor()
    board.connect("usb")
    assert board.gpio.control == 0b11110
    board.connect("audio")
    assert board.gpio.control == 0b10
    board.connect_sound()
    assert board.gpio.control == 0b1000010
    board.reset()
    assert board.gpio.control == 0b1000011
    board.connect()
    assert board.gpio.control == 0


def save_wav(path, rate, size, ears, seconds=0.5):
    """`ears` are functions of time from -1 to 1, one for each channel."""
    with wave.open(str(path), "wb") as file:
        file.setparams((len(ears), size, rate, 0, "NONE", None))
        top, offset = 2 ** (8 * size - 1) - 1, 128 if size == 1 else 0
        file.writeframes(b"".join((round(top * ear(i / rate)) + offset).to_bytes(size, "little", signed=size > 1)
                                  for i in range(round(rate * seconds)) for ear in ears))
    return str(path)


def strength(words, frequency):
    """How much of this frequency is in the samples of one ear, as a peak from 0 to 1, without the faded ends."""
    values = [(word ^ 0x8000) - 0x8000 for word in words][1000:-1000]
    parts = [sum(v * turn(2 * math.pi * frequency * (i + 1000) / audio_sound.RATE) for i, v in enumerate(values))
             for turn in (math.sin, math.cos)]
    return 2 * math.hypot(*parts) / len(values) / 32768


@pytest.mark.parametrize("rate", [8000, 11025, 44100, 48000])
@pytest.mark.parametrize("size", [1, 2, 3, 4])
def test_wav_keeps_pitch_and_ears(tmp_path, rate, size):
    path = save_wav(tmp_path / "a.wav", rate, size, [lambda t: 0.8 * math.sin(2 * math.pi * 500 * t),
                                                     lambda t: 0.4 * math.sin(2 * math.pi * 900 * t)])
    words = audio_sound.read_wav(path)
    assert abs(len(words) / 2 / audio_sound.RATE - 0.5) < 0.001
    left, right = words[::2], words[1::2]
    assert strength(left, 500) == pytest.approx(0.25, abs=0.01)
    assert strength(right, 900) == pytest.approx(0.125, abs=0.01)
    assert strength(left, 900) < 0.005 and strength(right, 500) < 0.005
    assert words[:2] == words[-2:] == [0, 0]


def test_a_long_wav_file_has_no_gaps_on_a_32_bit_board(tmp_path, monkeypatch):
    """The board's NumPy counts with 32 bits, so 48000 times a sample number overflows after 2.7 s (BUGS #195)."""
    np = pytest.importorskip("numpy")
    path, real = tmp_path / "long.wav", np.arange
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, 48000, 0, "NONE", ""))
        tone = np.round(8000 * np.sin(2 * np.pi * 440 * real(12 * 48000) / 48000))
        file.writeframes(tone.astype("<i2").tobytes())

    def narrow(*args, **kwargs):
        numbers = real(*args, **kwargs)
        return numbers.astype(np.int32) if numbers.dtype == np.int64 else numbers

    monkeypatch.setattr(np, "arange", narrow)
    words = np.array(audio_sound.read_wav(str(path)), np.uint16).astype(np.int16)[::2]
    block = round(audio_sound.RATE / 20)
    loud = np.abs(words[:len(words) // block * block].reshape(-1, block).astype(int)).max(1)
    assert len(words) == int(12 * audio_sound.RATE) and loud[1:-1].min() > 7000


def test_wav_mono_part_and_high_notes(tmp_path):
    def sound(t):                       # 500 Hz, then 1000 Hz. The 15 kHz must not come back as noise
        return 0.4 * math.sin(2 * math.pi * (500 if t < 0.5 else 1000) * t) + 0.4 * math.sin(2 * math.pi * 15000 * t)
    path = save_wav(tmp_path / "a.wav", 48000, 2, [sound], 1)
    words = audio_sound.read_wav(path, start=0.6, seconds=0.3, loud=0.9)
    assert words[::2] == words[1::2] and abs(len(words) / 2 / audio_sound.RATE - 0.3) < 0.001
    assert strength(words[::2], 1000) == pytest.approx(0.9, abs=0.03) and strength(words[::2], 500) < 0.01
    assert strength(words[::2], audio_sound.RATE - 15000) < 0.01
    with pytest.raises(ValueError, match="less than"):
        audio_sound.read_wav(path, start=5)


def test_loud_sound_needs_permission(tmp_path, monkeypatch):
    path, played = save_wav(tmp_path / "a.wav", 16000, 2, [lambda t: math.sin(3000 * t)]), []

    class Codec:
        def __init__(self, *_):
            played.append("reached the audio chip")
            raise RuntimeError
    monkeypatch.setattr(audio_sound, "AudioCodec", Codec)
    for level, off_ears in ((-19, False), (0, False), (1, True), (-58, True)):
        with pytest.raises(ValueError, match="level"):
            audio_sound.play_wav(None, path, level, off_ears=off_ears)
    assert not played
    for level, off_ears in ((-20, False), (0, True)):
        with pytest.raises(RuntimeError):
            audio_sound.play_wav(None, path, level, off_ears=off_ears)


def test_late_or_lost_samples_are_noticed():
    words = [0] * round(2 * audio_sound.RATE)
    replies = list(words)
    assert "in time" in audio_sound.in_time(words, (replies, 1.0, 500))
    for result in ((replies[1:], 1.0, 500), (replies, 1.1, 500), (replies, 1.0, 3)):
        with pytest.raises(AssertionError):
            audio_sound.in_time(words, result)
