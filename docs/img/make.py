"""Draw the README's block diagram, for light and dark pages.

    python docs/img/make.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERIF = "'Times New Roman',Times,'Liberation Serif',serif"
CODE = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
THEMES = {"light": dict(bg="#ffffff", ink="#191919"), "dark": dict(bg="#191919", ink="#efefef")}


def svg(name, theme, width, height, label, body):
    text = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'role="img" aria-label="{label}" font-family="{SERIF}">\n'
            f'<rect width="{width}" height="{height}" rx="8" fill="{THEMES[theme]["bg"]}"/>\n' + "\n".join(body) + "\n</svg>\n")
    (HERE / f"{name}-{theme}.svg").write_text(text)


def blocks(theme):
    """The whole chip, from its pads to the memory. Heavy lines are the way in, through a lane and out."""
    c, s = THEMES[theme], []
    ink, bg = c["ink"], c["bg"]

    def text(x, y, what, size=14, anchor="middle", bold=False, code=False, turn=False):
        extra = (' font-weight="bold"' if bold else "") + (f' font-family="{CODE}"' if code else "")
        extra += f' transform="rotate(-90 {x} {y})"' if turn else ""
        s.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}"{extra} fill="{ink}">{what}</text>')

    def box(x, y, w, h, *lines, width=1.1, fill=None):
        """A box with a bold name and smaller lines under it, centred."""
        s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill or bg}" stroke="{ink}" stroke-width="{width}"/>')
        first = y + h / 2 + 5 - 9 * (len(lines) - 1)
        for k, line in enumerate(lines):
            text(x + w / 2, first + 18 * k, line, 14 if k else 16, bold=not k)

    def wire(*points, heavy=False, start=False, end=True, control=False, bits=None):
        """A line with a filled head for data or a hollow one for control, and a slash with its width."""
        s.append(f'<path d="M{"L".join(f"{x} {y}" for x, y in points)}" fill="none" stroke="{ink}" stroke-width="{2.6 if heavy else 1.1}"/>')
        a, b = (11, 5) if heavy else (8, 3.5)
        for wanted, (x, y), (px, py) in ((start, points[0], points[1]), (end, points[-1], points[-2])):
            if wanted:
                dx, dy = (px > x) - (px < x), (py > y) - (py < y)       # from the tip back along the line
                s.append(f'<path d="M{x} {y}L{x + a * dx - b * dy} {y + a * dy - b * dx}L{x + a * dx + b * dy} {y + a * dy + b * dx}z" fill="{bg if control else ink}" stroke="{ink}"/>')
        if bits:
            x, y, n, side = bits
            s.append(f'<path d="M{x - 5} {y + 7}L{x + 5} {y - 7}" stroke="{ink}" stroke-width="1.1"/>')
            text(x + (9 if side == "right" else 1), y + (5 if side == "right" else -9), n, 13, "start" if side == "right" else "middle")

    def dot(x, y):
        s.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{ink}"/>')

    # the chip's edge and its pads: heavy arrows are the inputs and outputs of the whole chip
    s.append(f'<rect x="14" y="126" width="872" height="582" fill="none" stroke="{ink}" stroke-width="2"/>')
    for x1, x2, what in ((40, 580, "19 protocol pins"), (676, 866, "5 host pins")):
        text((x1 + x2) / 2, 20, what, 18, bold=True)
        s.append(f'<path d="M{x1} 36V28H{x2}V36" fill="none" stroke="{ink}" stroke-width="1.1"/>')
    for x, n, what, names, way, inside in (
            (110, 5, "5 inputs", "ui0-ui3, ui7", "in", 158), (300, 6, "6 outputs", "uo0-uo2, uo4, uo5, uo7", "out", 158),
            (490, 8, "8 two-way", "uio0-uio7", "both", 158), (628, 2, "clock, reset", "clk, rst_n", "in", 150),
            (733, 3, "3 inputs", "CS_n, SCK, MOSI", "in", 208), (832, 2, "2 outputs", "MISO, IRQ", "out", 208)):
        text(x, 54, what, 16, bold=True)
        text(x, 72, names, 13, code=True)
        ends = [(x, 80), (x, inside)]
        wire(*(reversed(ends) if way == "out" else ends), heavy=True, start=way == "both")
        for k in range(n):
            s.append(f'<rect x="{x + 15 * (k - (n - 1) / 2) - 5.5}" y="120.5" width="11" height="11" fill="{bg}" stroke="{ink}" stroke-width="1.6"/>')

    # pin units and host
    box(40, 158, 540, 24)
    text(310, 175, "Synchronizers and pad owners: any unit can use any protocol pin", 14)
    for k in range(4):
        x = 40 + 140 * k
        box(x, 208, 120, 62)
        text(x + 60, 230, f"U{k}", 16, bold=True)
        text(x + 35, 261, "rx", 14)
        text(x + 85, 261, "tx", 14)
        wire((x + 35, 182), (x + 35, 208))
        wire((x + 85, 208), (x + 85, 182))
        wire((x + 35, 270), (x + 35, 322), bits=(x + 35, 296, 18, "right"))
        wire((x + 85, 322), (x + 85, 270), bits=(x + 85, 296, 18, "right"))
    box(690, 208, 160, 62, "Host", "SPI, registers")
    wire((735, 270), (735, 322), bits=(735, 296, 18, "right"))
    wire((805, 322), (805, 270), bits=(805, 296, 18, "right"))

    # the channels
    s.append(f'<path d="M30 327H862" stroke="{ink}" stroke-width="10"/>')
    text(634, 312, "Channels", 16, bold=True)

    # two identical lanes
    for lane, x in enumerate((40, 470)):
        box(x, 390, 390, 200, width=2.6)
        text(x + 190, 414, f"Lane {lane}", 17, bold=True)
        wire((x + 60, 332), (x + 60, 430), heavy=True, end=False, bits=(x + 60, 372, 18, "right"))
        text(x + 70, 353, "I0, I1", 14, "start", code=True)
        wire((x + 12, 430), (x + 353, 430), heavy=True, end=False)
        dot(x + 60, 430)
        for k in range(12):
            c_x, on = x + 34 + 29 * k, k == (3, 7)[lane]
            wire((c_x, 430), (c_x, 448))
            box(c_x - 12.5, 448, 25, 26, fill=ink if on else None)
            s.append(f'<text x="{c_x}" y="466" text-anchor="middle" font-size="13" fill="{bg if on else ink}">{k}</text>')
            wire((c_x, 474), (c_x, 490), control=True)
        box(x + 21, 490, 345, 22)
        text(x + 193, 506, "ready logic, priority select", 14)
        wire((x + 12, 430), (x + 12, 547), (x + 30, 547))
        box(x + 30, 534, 68, 26)
        text(x + 64, 552, "a_lat", 14, code=True)
        s.append(f'<path d="M{x + 124} 526H{x + 178}L{x + 190} 542L{x + 202} 526H{x + 256}L{x + 230} 566H{x + 150}Z" fill="{bg}" stroke="{ink}" stroke-width="1.1"/>')
        text(x + 190, 560, "ALU", 15, bold=True)
        wire((x + 190, 512), (x + 190, 542), control=True)
        wire((x + 98, 547), (x + 138, 547))
        box(x + 276, 534, 68, 26)
        text(x + 310, 552, "r0-r3", 14, code=True)
        wire((x + 276, 547), (x + 243, 547))
        wire((x + 190, 566), (x + 190, 578), (x + 378, 578), (x + 378, 332), heavy=True)
        dot(x + 310, 578)
        wire((x + 310, 578), (x + 310, 560))
        text(x + 370, 353, "O0, O1", 14, "end", code=True)
        s.append(f'<path d="M{x + 373} 379L{x + 383} 365" stroke="{ink}" stroke-width="1.1"/>')
        text(x + 370, 377, "18", 13, "end")

    # the shared memory
    box(300, 634, 300, 46, "SRAM", "512 × 16, routines and data")
    wire((235, 590), (235, 657), (300, 657), start=True, bits=(235, 618, 16, "right"))
    wire((665, 590), (665, 657), (600, 657), start=True, bits=(665, 618, 16, "right"))
    wire((850, 239), (874, 239), (874, 694), (450, 694), (450, 680), start=True, bits=(760, 694, 16, "above"))
    text(26, 697, "tt_um_tripwire", 16, "start", bold=True, code=True)
    svg("blocks", theme, 900, 722, "Block diagram. The chip has 19 protocol pins, which are 5 inputs, 6 outputs and 8 two-way pins, and 5 host pins, plus clock and reset. Four pin units and the host exchange 18-bit tokens with two identical lanes over shared channels. In each lane a token reaches all 12 slots at once, priority select chooses one, and it controls the ALU, whose result goes back to the channels. The lanes and the host share one 512 by 16 SRAM", s)


if __name__ == "__main__":
    for theme in THEMES:
        blocks(theme)
