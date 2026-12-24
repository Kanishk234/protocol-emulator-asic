"""Plot pins from a recording (scripts/record_replays.py) and label the bytes on them.

When the board's player reports that a recording matches, the hardware's outputs were these waveforms on every
clock. The inputs are what the player sent to the chip.
"""

import gzip
import pathlib

CLOCK_US = 0.02
OFFSETS = {"ui": 0, "uio_in": 8, "uo": 16, "uio_out": 24, "uio_oe": 32}
LINE, INK, MUTED, GRID = "#257de0", "#191919", "#666666", "#e4e4e4"


class Recording:
    """Pin names are ui0, uo0, uio_out0, uio_oe0 and uio_in0. For an open-drain bus, uio_in is the line."""

    def __init__(self, path):
        raw = gzip.decompress(pathlib.Path(path).read_bytes())
        self.words, self.starts, clock = [], [], 0
        for i in range(0, len(raw), 8):
            word = int.from_bytes(raw[i:i + 8], "little")
            self.words.append(word)
            self.starts.append(clock)
            clock += word >> 43
        self.clocks = clock

    def edges(self, pin):
        """[(clock, new level)], starting with the level at clock 0."""
        name = pin.rstrip("0123456789")
        bit, out = OFFSETS[name] + int(pin[len(name):]), []
        for start, word in zip(self.starts, self.words):
            level = word >> bit & 1
            if not out or out[-1][1] != level:
                out.append((start, level))
        return out


def sampler(edges):
    """A function giving the level at a clock."""
    from bisect import bisect_right
    clocks = [clock for clock, _ in edges]
    return lambda clock: edges[max(0, bisect_right(clocks, clock) - 1)][1]


def uart_bytes(edges, baud, begin=0):
    """[(start, end, value)] of good 8N1 frames."""
    level, bit, out, free = sampler(edges), 50e6 / baud, [], begin
    for clock, value in edges[1:]:
        if value == 0 and clock >= free:
            bits = [level(clock + (i + 0.5) * bit) for i in range(10)]
            if bits[0] == 0 and bits[9] == 1:
                out.append((clock, clock + 10 * bit, sum(b << i for i, b in enumerate(bits[1:9]))))
                free = clock + 9.5 * bit
    return out


def spi_bytes(sck, data, select):
    """Mode 0, MSB first, while select is low."""
    level, chosen, out, bits = sampler(data), sampler(select), [], []
    for clock, value in sck[1:]:
        if chosen(clock):
            bits = []
        elif value:
            bits.append((clock, level(clock - 1)))
            if len(bits) == 8:
                out.append((bits[0][0], clock, int("".join(str(b) for _, b in bits), 2)))
                bits = []
    return out


def i2c_bytes(sda, scl):
    """Every byte between START and STOP. The ninth bit is dropped."""
    level, clock_level, out, bits, active = sampler(sda), sampler(scl), [], [], False
    events = sorted([(c, 0, v) for c, v in sda[1:]] + [(c, 1, v) for c, v in scl[1:]])
    for clock, is_scl, value in events:
        if not is_scl and clock_level(clock) and clock_level(clock - 1):
            active, bits = value == 0, []                   # START, or STOP
        elif is_scl and value and active:
            bits.append((clock, level(clock)))
            if len(bits) == 9:
                out.append((bits[0][0], bits[7][0], int("".join(str(b) for _, b in bits[:8]), 2)))
                bits = []
    return out


def plot(recording, rows, title, window=None):
    """`rows` is [(label, pin, bytes or None)]. `window` is (first clock, last clock)."""
    import matplotlib.pyplot as plt

    first, last = window or (0, recording.clocks)
    figure, axis = plt.subplots(figsize=(12, 0.9 * len(rows) + 1.1), facecolor="#ffffff")
    axis.set_facecolor("#ffffff")
    for row, (label, pin, values) in enumerate(rows):
        base = -1.7 * row
        edges = recording.edges(pin)
        inside = [(first, sampler(edges)(first))] + [e for e in edges if first < e[0] < last]
        x = [(clock - first) * CLOCK_US for clock, _ in inside] + [(last - first) * CLOCK_US]
        y = [base + level for _, level in inside]
        axis.step(x, y + y[-1:], where="post", color=LINE, linewidth=1.5)
        axis.text(-0.01, base + 0.5, label, transform=axis.get_yaxis_transform(), ha="right", va="center", color=INK)
        for start, end, value in values or []:
            if first <= start and end <= last:
                axis.text(((start + end) / 2 - first) * CLOCK_US, base + 1.12, f"{value:02X}", ha="center",
                          va="bottom", color=INK, fontsize=9)
    axis.set(xlim=(0, (last - first) * CLOCK_US), ylim=(-1.7 * (len(rows) - 1) - 0.3, 1.6), yticks=[])
    axis.set_xlabel("microseconds", color=MUTED)
    axis.set_title(title, loc="left", color=INK)
    axis.tick_params(colors=MUTED)
    axis.grid(axis="x", color=GRID, linewidth=0.7)
    axis.set_axisbelow(True)
    for side in ("top", "left", "right"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(GRID)
    figure.tight_layout()
    return figure
