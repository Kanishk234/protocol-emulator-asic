"""Deterministic 8N1 stimulus; optional seed varies payloads, not bit timing."""

from functools import lru_cache


@lru_cache(maxsize=1)
def frame_byte(frame, seed):
    if seed is None:
        return (0xA6, 0x5A, 0x00, 0xFF)[frame & 3]
    if not 0 <= seed < 2**32:
        raise ValueError('L2 stimulus seed must be an unsigned 32-bit integer')
    mask = (1 << 64) - 1
    value = ((frame * 0x9E3779B97F4A7C15) ^ (seed * 0xD1B54A32D192ED03)) & mask
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & mask
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & mask
    return (value ^ (value >> 31)) & 0xFF


def rx_bit(cycle, seed=None):
    if cycle < 0:
        raise ValueError('L2 stimulus clock must be nonnegative')
    bit = (cycle // 8) % 10
    if bit == 0:
        return 0
    if bit == 9:
        return 1
    return (frame_byte(cycle // 80, seed) >> (bit - 1)) & 1
