"""Sound through the board's audio chip: the shipped i2c_controller sets it up, then the shipped i2s sends the samples.

The register settings are those of PYNQ's own driver (audio_adau1761.cpp), with the sample rate as the Linux driver sets
it. Both clocks come from the same 50 MHz: the audio chip's PLL makes 12.5 MHz * 4 = 50 MHz, and one stereo sample
takes 3 * 1024 of those clocks, so the two can never drift apart.
"""

import math
import os
from time import sleep

from .audio_codec import CLOCK_CONTROL, AudioCodec
from .selftest import build

PLL = [0, 0, 0, 0, 4 << 3]                  # times 4, no fraction
RATE = 50e6 / (3 * 1024)                    # 16276 samples per second, for each ear
SERIAL_PORT = 0x4015
# In this order. Each one starts at 0, except 0x40EB.
SETTINGS = [
    (SERIAL_PORT, 0x00),                    # the audio chip listens to our clocks and never drives them
    (0x40F9, 0x7F), (0x40FA, 0x03),         # clocks for its inner parts
    (0x4016, 0x20),                         # 32 bit clocks per sample
    (0x4017, 0x03), (0x40F8, 0x03), (0x40EB, 0x04),     # a third of the full sample rate
    (0x40F2, 0x01),                         # sound from the I2S wires goes to the DACs
    (0x402A, 0x03), (0x4029, 0x03),         # DACs and output stage on
    (0x401C, 0x21), (0x401E, 0x41),         # left DAC to the left output, right to the right
]
HEADPHONES = 0x4023, 0x4024                 # left and right volume
MAX_LEVEL = -20                             # dB. Above this it could be too loud for ears


def play(board, words, level=-30, reads=40):
    """Play 16-bit samples, left and right in turn. Returns the received words, seconds, and fewest words waiting."""
    if not -57 <= level <= MAX_LEVEL:
        raise ValueError(f"the level must be from -57 to {MAX_LEVEL} dB")
    codec = AudioCodec(board, 130, PLL)
    codec.clean_start(reads)
    codec.lock_time(codec.restart_pll(reads))
    codec.write(CLOCK_CONTROL, [0x0F])
    settings = SETTINGS + [(register, 57 + level << 2 | 3) for register in HEADPHONES]
    try:
        for register, value in settings:
            codec.write(register, [value])
            codec.expect(f"{register:#06x}", codec.read(register), [value])
        codec.expect("serial port", codec.read(SERIAL_PORT), [0])   # else two outputs would drive the same wire
        sleep(0.001)                                                # the last STOP must leave the wires first
        board.connect_sound()
        board.load(build("i2s", FS=round(RATE)))
        result = board.exchange(words)
        flags = board.unit_flags()
        if any(flags):
            raise AssertionError(f"I2S: pin unit flags {flags}")
    finally:                                                        # headphones off first, then the rest
        codec = AudioCodec(board, 130, PLL)
        for register, _ in reversed(settings):
            codec.write(register, [0x01 if register == 0x40EB else 0])
        codec.empty_volumes()
        sleep(0.001)
        board.connect()
    return result


def tone(frequency, seconds, left=True, right=True, loud=0.25):
    """A sine wave that fades in and out over 10 ms, so that it does not click. A frequency of 0 is silence."""
    count, fade, words = round(seconds * RATE), 0.01 * RATE, []
    for i in range(count):
        size = 32767 * loud * min(1, i / fade, (count - 1 - i) / fade) if frequency else 0
        value = round(size * math.sin(2 * math.pi * frequency * i / RATE)) & 0xFFFF
        words += [value * left, value * right]
    return words


def program(beeps):
    """Left ear, right ear, the first line of Beethoven's Ode to Joy, then a number of beeps to count."""
    words = tone(0, 0.5) + tone(440, 1, right=False) + tone(0, 0.5) + tone(660, 1, left=False) + tone(0, 0.7)
    e, f, g, d, c = 329.6, 349.2, 392.0, 293.7, 261.6
    for note, beats in [(n, 1) for n in (e, e, f, g, g, f, e, d, c, c, d, e)] + [(e, 1.5), (d, 0.5), (d, 2)]:
        words += tone(note, 0.35 * beats)
    words += tone(0, 1)
    for _ in range(beeps):
        words += tone(880, 0.15) + tone(0, 0.45)
    return words + tone(0, 0.2)


def listen(board, level=-30, beeps=None):
    """Play the program with 3 to 9 beeps. Returns (beeps, a line of text that does not give the number away)."""
    beeps = beeps or 3 + os.urandom(1)[0] % 7
    words = program(beeps)
    received, seconds, lowest = play(board, words, level)
    expected = len(words) / (2 * RATE)
    if len(received) != len(words) or abs(seconds - expected) > 0.02 or lowest < 16:
        raise AssertionError(f"I2S: {len(received)} of {len(words)} words in {seconds:.3f} s instead of "
                             f"{expected:.3f} s, at least {lowest} waiting")
    return beeps, (f"I2S to the audio chip at {RATE:.0f} samples per second: every sample was sent in time. "
                   "Only a listener can tell if the sound is right")
