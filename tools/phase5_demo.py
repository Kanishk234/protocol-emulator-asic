"""Render early waveform windows from test VCDs and independent decoder annotations."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def read_vcd(path):
    lines = path.read_text().splitlines()
    scale = next(int(re.fullmatch(r"\$timescale (\d+)\s*ns \$end", s)[1])
                 for s in lines if s.startswith("$timescale"))
    names = {fields[3]: fields[4] for s in lines if s.startswith("$var")
             for fields in [s.split()] if fields[2] == "1"}
    signals = {name: [] for name in names.values()}
    clock = 0
    for line in lines:
        if line.startswith("#"):
            clock = int(line[1:])
        elif line[:1] in ("0", "1") and line[1:] in names:
            signals[names[line[1:]]].append((clock, int(line[0])))
    return scale, signals


def decode(path, decoder, annotation):
    out = subprocess.check_output(["sigrok-cli", "-i", str(path), "-I", "vcd",
                                   "-P", decoder, "-A", annotation,
                                   "--protocol-decoder-samplenum"], text=True)
    return [(int(a), int(b), label) for a, b, label in
            re.findall(r"(?m)^(\d+)-(\d+) [^:]+: (.+)$", out)]


def draw(path, title, decoder, annotation, output, i2c):
    scale, signals = read_vcd(path)
    marks = decode(path, decoder, annotation)
    if i2c:
        ack = next(m for m in marks if m[2] == "ACK")
        # Sigrok counts one sample per VCD tick for these captures.
        rises = [t for t, high in signals["scl"] if high and ack[0] <= t <= ack[1] + 20]
        assert rises, ack
        assert ack[1] - ack[0] in range(960, 1041), "Expected a 1 MHz ACK cell"
        start, end = ack[0] - 2200, ack[1] + 1000
        marks = [m for m in marks if m[2] == "ACK"]
    else:
        assert len(marks) >= 2
        start, end = max(0, marks[0][0] - (marks[0][1] - marks[0][0]) // 5), marks[1][1]
    fig, ax = plt.subplots(figsize=(8, 2.8), layout="constrained")
    names = list(signals)
    for index, name in enumerate(names):
        samples = signals[name]
        before = [level for t, level in samples if t <= start]
        window = [(start, before[-1] if before else samples[0][1])]
        window += [(t, level) for t, level in samples if start < t <= end]
        window.append((end, window[-1][1]))
        ax.step([t * scale / 1000 for t, _ in window],
                [2 * index + level for _, level in window], where="post")
    for a, b, label in marks:
        if a >= start and b <= end:
            ax.axvspan(a * scale / 1000, b * scale / 1000, alpha=.12, color="#008276")
            ax.text((a + b) * scale / 2000, 2 * len(names) - .55, label, ha="center")
    ax.set(xlabel="Simulated time (µs)", yticks=[2 * i + .5 for i in range(len(names))],
           yticklabels=names, ylim=(-.3, 2 * len(names) + .1), title=title)
    fig.savefig(output, dpi=150)
    plt.close(fig)
    return {"capture_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "image_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "decoder": decoder, "annotation": annotation, "window_vcd_ticks": [start, end]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("i2c", type=Path)
    parser.add_argument("multicast", type=Path)
    parser.add_argument("loop", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = {}
    cases = (
        ("i2c-ack", args.i2c, "I2C 1 MHz target ACK", "i2c:scl=scl:sda=sda", "i2c", True),
        ("uart-multicast", args.multicast, "UART RX multicast and echo", "uart:rx=rx:baudrate=115200:format=hex", "uart=rx-data", False),
        ("uart-loop", args.loop, "UART two-lane loopback", "uart:rx=rx:baudrate=460800:format=hex", "uart=rx-data", False),
    )
    args.output.mkdir(parents=True, exist_ok=True)
    for name, path, title, decoder, annotations, i2c in cases:
        rows[name] = draw(path, title, decoder, annotations, args.output / f"{name}.png", i2c)
    (args.output / "waveforms.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
