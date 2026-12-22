"""Plot the measured points in a Phase 5 digital impairment receipt."""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sweeps = json.loads(args.receipt.read_text())["sweeps"]
    args.output.mkdir(parents=True, exist_ok=True)
    for name, prefix in (("uart", "UART"), ("spi", "SPI"), ("i2c", "I2C"), ("onewire", "1-Wire")):
        selected = [(label, points) for label, points in sweeps.items() if label.startswith(prefix)]
        fig, axes = plt.subplots(len(selected), 1, figsize=(8, 1.8 * len(selected) + 0.6), squeeze=False)
        fig.suptitle(f"{prefix} tolerance in 50 MHz digital simulation")
        for axis, (label, points) in zip(axes[:, 0], selected):
            for passed, color in ((True, "#177245"), (False, "#ad2d30")):
                values = [point["value"] for point in points if point["pass"] == passed]
                axis.scatter(values, [int(passed)] * len(values), c=color, s=25)
            axis.set(yticks=[0, 1], yticklabels=["Fail", "Pass"], ylim=(-0.35, 1.35), xlabel=label)
            axis.grid(axis="x", alpha=0.24)
        fig.tight_layout()
        fig.savefig(args.output / f"phase5-{name}-tolerance.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    main()
