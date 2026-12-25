"""10BASE-T frames and Manchester line cells, written from IEEE 802.3 for the eth10_* demos.

A half bit ("cell") lasts 50 ns. A 0 is high then low, a 1 is low then high. Bytes go LSB first.
"""

import zlib

PREAMBLE = bytes([0x55] * 7 + [0xD5])


def frame(body):
    """Preamble, SFD, the 60-byte body and its FCS."""
    if len(body) != 60:
        raise ValueError("the demo sends minimum-size frames: 60 bytes before the FCS")
    return PREAMBLE + bytes(body) + zlib.crc32(body).to_bytes(4, "little")


def cells(data):
    """Line levels, one per 50 ns half bit."""
    out = []
    for byte in data:
        for i in range(8):
            bit = byte >> i & 1
            out += [1 - bit, bit]
    return out


def word(byte):
    """The 16 cells of a byte as a word, first cell in bit 0."""
    return sum(level << i for i, level in enumerate(cells([byte])))


def bits(levels):
    """Cells back to bits, stopping at the first code violation (the end of a frame)."""
    out = []
    for first, second in zip(levels[::2], levels[1::2]):
        if first == second:
            break
        out.append(second)
    return out


def body(data_bits):
    """The bytes after the start-of-frame delimiter (body and FCS), or None if there is no delimiter."""
    for k in range(len(data_bits) - 1):
        if data_bits[k] and data_bits[k + 1]:
            rest = data_bits[k + 2:]
            return bytes(sum(rest[8 * j + i] << i for i in range(8)) for j in range(len(rest) // 8))
    return None


def fcs_ok(received):
    """True when the last 4 bytes of a 64-byte frame are its FCS."""
    return len(received) >= 64 and zlib.crc32(received[:60]) == int.from_bytes(received[60:64], "little")
