"""Sound through the board's audio chip: the shipped i2c_controller sets it up, then i2s_play sends the samples.

The register settings are those of PYNQ's own driver (audio_adau1761.cpp), with the sample rate as the Linux driver sets
it. Both clocks come from the same 50 MHz: the audio chip's PLL makes 12.5 MHz * 4 = 50 MHz, and one stereo sample
takes 2 * 1024 of those clocks, so the two can never drift apart.
"""

import math
import os
import wave
from time import sleep

from .audio_codec import CLOCK_CONTROL, AudioCodec
from .selftest import build

PLL = [0, 0, 0, 0, 4 << 3]                  # times 4, no fraction
RATE = 50e6 / (2 * 1024)                    # 24414 samples per second, for each ear
SERIAL_PORT = 0x4015
# In this order. Each one starts at 0, except 0x40EB.
SETTINGS = [
    (SERIAL_PORT, 0x00),                    # the audio chip listens to our clocks and never drives them
    (0x40F9, 0x7F), (0x40FA, 0x03),         # clocks for its inner parts
    (0x4016, 0x20),                         # 32 bit clocks per sample
    (0x4017, 0x04), (0x40F8, 0x04), (0x40EB, 0x03),     # half of the full sample rate
    (0x40F2, 0x01),                         # sound from the I2S wires goes to the DACs
    (0x402A, 0x03), (0x4029, 0x03),         # DACs and output stage on
    (0x401C, 0x21), (0x401E, 0x41),         # left DAC to the left output, right to the right
]
HEADPHONES = 0x4023, 0x4024                 # left and right volume
MAX_LEVEL = -20                             # dB. Above this it could be too loud for ears
EAR_LOUD, FULL_LOUD = 0.25, 0.9             # the highest peak in a sound, where 1 is the most that fits in 16 bits


def play(board, words, level=-30, reads=40, limit=MAX_LEVEL):
    """Play 16-bit samples, left and right in turn. Returns the replies, seconds, and fewest words waiting."""
    if not -57 <= level <= limit:
        raise ValueError(f"the level must be from -57 to {limit} dB")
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
        board.load(build("i2s_play", FS=round(RATE)))
        result = board.exchange(words, per_reply=2)                 # one reply for each left and right pair
        sleep(0.001)                                                # the last pair is still on the wires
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


def tone(frequency, seconds, left=True, right=True, loud=EAR_LOUD):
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
    return beeps, in_time(words, play(board, words, level)) + " Only a listener can tell if the sound is right"


def in_time(words, result):
    """Check what play() returned: no sample was lost, and none was late."""
    replies, seconds, lowest = result
    expected = len(words) / (2 * RATE)
    if 2 * len(replies) != len(words) or abs(seconds - expected) > 0.02 or lowest < 16:
        raise AssertionError(f"I2S: {2 * len(replies)} of {len(words)} words in {seconds:.3f} s instead of "
                             f"{expected:.3f} s, at least {lowest} waiting")
    return f"I2S to the audio chip at {RATE:.0f} samples per second: all {len(words)} samples were sent in time."


def read_wav(path, start=0, seconds=60, loud=EAR_LOUD):
    """Part of an uncompressed WAV file as words for play(). Works with 8 to 32 bits, mono or stereo, at any rate."""
    import numpy as np                      # here, because only this function needs it
    with wave.open(path) as file:
        channels, size, rate, total = file.getparams()[:4]
        file.setpos(min(round(start * rate), total))
        data = np.frombuffer(file.readframes(round(seconds * rate)), np.uint8).reshape(-1, size)
    if len(data) < channels * rate // 10:
        raise ValueError(f"{path} has less than 0.1 s of sound from {start} s on")
    whole = np.zeros((len(data), 4), np.uint8)
    whole[:, 4 - size:] = data              # the top bytes of a 32-bit number
    if size == 1:
        whole[:, 3] ^= 0x80                 # 8-bit WAV files count from 0, with silence at 128
    sound = whole.view("<i4").reshape(-1, channels).astype(np.float32) / 2**31
    times = np.arange(int(len(sound) * RATE / rate)) * rate / RATE
    ears = []
    for ear in (sound[:, 0], sound[:, min(1, channels - 1)]):
        ear = ear - ear.mean()
        if rate > RATE:                     # take out notes that are too high for our rate, or they come back as noise
            cut, k = 0.92 * RATE / rate, np.arange(-128, 129)
            taps = np.sinc(cut * k) * np.blackman(257)
            ear = np.convolve(ear, (taps / taps.sum()).astype(np.float32), "same")
        ears.append(np.interp(times, np.arange(len(ear)), ear))
    both = np.stack(ears, 1)
    both *= 32767 * loud / max(abs(both).max(), 1e-9)
    fade = np.minimum(1, np.minimum(np.arange(len(both)), np.arange(len(both))[::-1]) / (0.05 * RATE))
    return (np.round(both * fade[:, None]).astype(np.int32) & 0xFFFF).ravel().tolist()


def play_wav(board, path, level=-30, start=0, seconds=60, off_ears=False):
    """Play part of a WAV file. off_ears=True allows up to 0 dB, which can hurt: only for headphones on a table."""
    if off_ears:
        words, limit = read_wav(path, start, seconds, FULL_LOUD), 0
    else:
        words, limit = read_wav(path, start, seconds), MAX_LEVEL
    return in_time(words, play(board, words, level, limit=limit))
