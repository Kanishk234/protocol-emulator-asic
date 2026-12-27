"""Checks the picture of fpga/pynq-z2/text_screen.v: decodes the TMDS symbols of one frame and compares every pixel.

Use: `check_text_picture.py text FOLDER` writes the text to send, `check_text_picture.py picture FOLDER` checks the frame.
Timing from CEA-861 format 4 (1280 x 720 at 60 Hz), decoder from DVI 1.0. It shares only the font with the circuit.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from host.screen import layout  # noqa: E402

CONTROL = {0b1101010100: 0, 0b0010101011: 1, 0b0101010100: 2, 0b1010101011: 3}


def stream():
    first = b"\x0c" + b"X" * 25 + b"\n" * 6 + b"X"              # too long and too low: must not show or do harm
    return first + layout("HELLO JUDGES 0123456789 [\\]^_ ()*+,-./ :;<=>?@")


def grid(data):
    rows, row, column = [[" "] * 20 for _ in range(5)], 0, 0
    for char in data[data.rindex(b"\x0c") + 1:].decode():
        if char == "\n":
            row, column = row + 1, 0
        else:
            rows[row][column], column = char, column + 1
    return rows


def decode(symbol):
    """8 data bits of a 10-bit symbol."""
    q = symbol ^ 0xFF if symbol >> 9 else symbol
    same = 0 if symbol >> 8 & 1 else 1
    return q & 1 | sum(((q >> k ^ q >> k - 1) & 1 ^ same) << k for k in range(1, 8))


def check(folder):
    font = (ROOT / "fpga/pynq-z2/text_font.mem").read_text().split()
    frame = [int(word, 16) for word in (folder / "frame.hex").read_text().split()]
    lanes = [[word >> shift & 1023 for word in frame] for shift in (0, 10, 20)]
    known, blue = {}, lanes[0]
    # The first line is a few pixels longer, because the symbols come later than the position. So count from its end.
    start = next(i for i, symbol in enumerate(blue) if i > 100 and symbol in CONTROL) - 1280
    assert 0 <= start < 10, start
    text, lit = grid(stream()), 0
    for y in range(750):
        base = start + 1650 * y
        syncs = [CONTROL.get(symbol) for symbol in blue[base:base + 1650]]
        for x in range(1650):
            if x < 1280 and y < 720:
                continue
            here = x + 1650 * y
            hsync = 1390 <= x < 1430
            vsync = 1650 * 725 + 1390 <= here < 1650 * 730 + 1390
            assert syncs[x] == vsync * 2 + hsync, (x, y, syncs[x])
        if y >= 720:
            continue
        row, line = divmod(y - 40, 128)
        want = "0" * 1280
        if 0 <= y - 40 < 640:
            want = "".join(f"{int(font[(ord(char) - 32) * 128 + line], 16):064b}" for char in text[row])
        lit += want.count("1")
        for lane in lanes:
            for symbol in set(lane[base:base + 1280]) - known.keys():
                known[symbol] = {0: "0", 255: "1"}[decode(symbol)]
            assert "".join(known[symbol] for symbol in lane[base:base + 1280]) == want, (y, "wrong pixels")
    ones = [sum(symbol.bit_count() for symbol in lane[start:start + 1280]) for lane in lanes]
    assert lit > 20_000 and all(abs(count - 6400) <= 12 for count in ones), (lit, ones)
    print(f"text_picture: PASS, 921600 pixels and the timing of a frame are right, {lit} pixels are white")


if __name__ == "__main__":
    what, folder = sys.argv[1], Path(sys.argv[2])
    if what == "text":
        (folder / "text.hex").write_text("\n".join(f"{byte:02x}" for byte in stream()) + "\n")
    else:
        check(folder)
