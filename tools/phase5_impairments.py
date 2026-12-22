"""Deterministic digital impairment sweeps on the independent TRIPWIRE model."""
import argparse
import hashlib
import json
from pathlib import Path

from kernels import load_program, spi_target
from kernels.tests import test_i2c_target as i2c
from protomodels import uart
from protomodels.onewire import OneWireDevice, US
from protomodels.spi import SPIController
from tripsim import Chip
from tripsim.isa import TAG_CTRL, TAG_DATA

ROOT = Path(__file__).resolve().parents[1]


class DelayedRise:
    """Digital approximation. Falling edges are immediate."""
    def __init__(self, clocks):
        self.clocks = clocks
        self.age = clocks + 1

    def __call__(self, released):
        self.age = self.age + 1 if released else 0
        return int(self.age > self.clocks)


def uart_case(ppm=0, jitter=0, glitch=0):
    chip = Chip()
    chip.settle_inputs(ui=1)
    load_program(chip, "uart", BAUD=1_000_000)
    message = bytes((0, 255, 85, 170, 129, 126))
    wave = uart.encode(message, 50 * (1 + ppm / 1_000_000))
    if jitter:
        edges = [i for i in range(1, len(wave)) if wave[i] != wave[i - 1]]
        distorted = [1] * len(wave)
        start, level = 0, 1
        for index, edge in enumerate(edges):
            moved = edge + (jitter if index % 2 else -jitter)
            distorted[start:moved] = [level] * (moved - start)
            start, level = moved, wave[edge]
        distorted[start:] = [level] * (len(wave) - start)
        wave = distorted
    if glitch:
        wave[75:75 + glitch] = [0] * glitch
    for level in wave:
        chip.ui_in = level
        chip.step()
    return list(chip.host_out) == [(TAG_DATA, byte) for byte in message]


def i2c_case(delay):
    chip, controller = i2c.setup(125)
    scl_rise, sda_rise = DelayedRise(delay), DelayedRise(delay)
    for _ in range(20_000):
        _, out, oe = chip.outputs()
        released = ~(oe & ~out)
        scl = scl_rise(controller.scl and released & 2)
        sda = sda_rise(controller.sda and released & 1)
        chip.uio_in = 0xFC | (scl << 1) | sda
        chip.step()
        controller.step(scl, sda)
        if controller.done():
            return i2c.correct(chip, controller) and not chip.pins[0].flags["OVERRUN"]
    return False


class AlternatingSPI(SPIController):
    """Vary SCK half-cell length while retaining the peer's sample edge."""
    def __init__(self, jitter):
        super().__init__(half=12, gap=32, tcss=12)
        self.jitter = jitter
        self.phase = 0

    def _hold(self, count):
        if not self.cs and count == self.h:
            self.phase += 1
            count += self.jitter if self.phase % 2 else -self.jitter
        return (yield from super()._hold(count))


def spi_case(jitter):
    chip = Chip(lanes=1)
    chip.settle_inputs(ui=4)
    spi_target.load(chip, mosi=0, sck=1, cs=2, miso=0, miso_edge="rise")
    transmit, receive = bytes((0x81, 0x55, 0xAA)), [0x5A, 0x3C, 0x0F]
    for byte in receive:
        chip.host_push(byte)
    ctrl = AlternatingSPI(jitter)
    ctrl.transfer(transmit)
    for _ in range(4_000):
        _, out, oe = chip.outputs()
        sck, mosi, cs = ctrl.step((out & 1) if oe & 1 else 1)
        chip.ui_in = (cs << 2) | (sck << 1) | mosi
        chip.step()
        if ctrl.done():
            chip.run_for(20)
            return (ctrl.results == [receive]
                    and [d for tag, d in chip.host_out if tag == TAG_DATA] == list(transmit))
    return False


def onewire_case(delay):
    chip = Chip(lanes=1)
    chip.settle_inputs(uio=0xFF)
    load_program(chip, "onewire")
    device, rise = OneWireDevice(), DelayedRise(delay)
    chip.host_push(0, tag=TAG_CTRL)
    chip.host_push(0x33)
    for _ in range(8):
        chip.host_push(1, tag=TAG_CTRL)
    for _ in range(1000 * US + 9 * 8 * 70 * US + 200 * US):
        _, out, oe = chip.outputs()
        bus = rise(device.drive and not (oe & ~out & 1))
        chip.uio_in = 0xFE | bus
        chip.step()
        device.step(bus)
        observed = [v for tag, v in chip.host_out if tag == TAG_DATA]
        if len(observed) >= 9:
            return observed == [0, *device.rom] and device.received == [0x33]
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sweeps = {
        "UART RX drift (ppm)": (range(-80000, 80001, 10000), uart_case),
        "UART RX alternating edge jitter (clocks)": (range(0, 26, 2), lambda n: uart_case(jitter=n)),
        "UART RX idle glitch (clocks)": (range(0, 51, 5), lambda n: uart_case(glitch=n)),
        "SPI target alternating half-period jitter (clocks)": (range(12), spi_case),
        "I2C target digital rise delay (clocks)": (range(0, 51, 5), i2c_case),
        "1-Wire ROM digital rise delay (clocks)": ((0, 50, 100, 200, 400, 800), onewire_case),
    }
    results = {}
    for title, (values, case) in sweeps.items():
        rows = []
        for value in values:
            passed = case(value)
            rows.append({"value": value, "pass": passed})
            print(title, value, passed, flush=True)
        assert any(row["value"] == 0 and row["pass"] for row in rows), title
        results[title] = rows
    files = [Path(__file__)]
    for directory in ("tools/kernels", "tools/tripsim", "tools/tripc", "tools/protomodels", "programs"):
        files.extend(p for p in (ROOT / directory).rglob("*") if p.suffix in {".py", ".trw"})
    receipt = {"scope": "50 MHz digital model only. One impairment at a time.",
               "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in sorted(files)}, "sweeps": results}
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
