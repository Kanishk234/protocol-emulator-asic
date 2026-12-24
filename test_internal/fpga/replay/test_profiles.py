"""Run one model-level firmware test (tools/kernels/tests) on the chip RTL.

REPLAY_PROFILE names it as module::function[parameter set]. The test keeps its own device model, decoder and
assertions. Only the chip under it changes: RtlChip has the few calls these tests use, and moves the program and
every host token through the host SPI pins. A test that looks inside tripsim fails here and is not recorded.

REPLAY_EAGER=1 helps tests that expect host tokens to move at once, which takes 200 to 600 clocks over SPI. It
queues the first HOST_IN words before the program starts, and lets HOST_OUT empty before the test looks at it.
"""

from collections import deque
import importlib
import itertools
import os
import pathlib
import sys
from types import SimpleNamespace

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from chiplib import ROOT
import tripc
import tripsim
from host import HM, frame_read, frame_write, load_sequence
from host.host import UNITS

HALF = 4                                                    # SCK = clk/8


def tick():
    """Wait for the next falling clock edge from ordinary (not async) test code."""
    import greenlet
    greenlet.getcurrent().parent.switch()


class SettledQueue(deque):
    """HOST_OUT that is read out completely whenever the test looks at it."""

    chip = None

    def settle(self):
        quiet = 0
        while quiet < 200:
            self.chip._clocks(1)
            quiet = 0 if self.chip.irq or self.chip.host_pins != 0x10 else quiet + 1

    def __iter__(self):
        self.settle()
        return super().__iter__()

    def __len__(self):
        self.settle()
        return super().__len__()

    def popleft(self):
        self.settle()
        return super().popleft()


class RtlChip:
    dut = None

    def __init__(self, **_):                                # lane count and FIFO depth are fixed in the RTL
        self.ui_in, self.uio_in, self.cycle = 0, 0xFF, 0
        self.host_in, self.host_out, self.observers = deque(), deque(), []
        self.pads, self.host_pins, self.running = (0, 0, 0), 0x10, False
        self.query = self.answer = None
        self.bus, self.image, self.idle = self._host(), None, None
        if "REPLAY_EAGER" in os.environ:
            self.host_out = SettledQueue()
            self.host_out.chip = self

    def settle_inputs(self, ui=None, uio=None):
        self.ui_in = self.ui_in if ui is None else ui
        self.uio_in = self.uio_in if uio is None else uio
        self.idle = self.ui_in, self.uio_in                 # held while an eager program loads

    def host_push(self, data, tag=0):
        self.host_in.append((tag, data))

    def outputs(self):
        return self.pads

    @property
    def pins(self):
        """Only the sticky error flags, read over the host port. This takes chip time."""
        self.query, self.answer = (HM["unit_flags"], UNITS), None
        while self.answer is None:
            self._clocks(1)
        return [SimpleNamespace(flags={"OVERRUN": word & 1, "LATE": word >> 1 & 1}) for word in self.answer]

    def step(self):
        self._clocks(1)
        for observer in self.observers:
            observer(self)

    def run_for(self, n, env=None):
        if env is None and not self.observers:
            self._clocks(n)
            return
        for _ in range(n):
            if env is not None:
                env(self)
            self.step()

    def _clocks(self, n):
        d = self.dut
        if self.image:
            image, self.image = self.image, None
            self._start(image)
        for _ in range(n):
            if self.running:
                next(self.bus)
            d.ui_drv.value = self.ui_in & 0x8F | self.host_pins
            d.uio_in.value = self.uio_in & 0xFF
            tick()
            uo = int(d.uo_out.value)
            self.miso, self.irq = uo >> 3 & 1, uo >> 6 & 1
            self.pads = uo & 0xB7, int(d.uio_out.value), int(d.uio_oe.value)     # hide the host's MISO and IRQ
            self.cycle += 1

    # ------------------------------------------------------------ host SPI, one step per clock
    def _frame(self, data):
        reply = []
        self.host_pins = 0
        for _ in range(HALF):
            yield
        for byte in data:
            value = 0
            for bit in range(7, -1, -1):
                self.host_pins = (byte >> bit & 1) << 6
                for _ in range(HALF):
                    yield
                value = value << 1 | self.miso
                self.host_pins |= 0x20
                for _ in range(HALF):
                    yield
            reply.append(value)
        self.host_pins = 0
        for _ in range(HALF):
            yield
        self.host_pins = 0x10
        for _ in range(3 * HALF):
            yield
        return bytes(reply)

    def _read(self, address, count):
        out, parse = frame_read(address, count)
        return parse((yield from self._frame(out)))

    def _host(self):
        """Take tokens only while IRQ shows one (HOST_OUT interrupt), then push when HOST_IN is free."""
        while True:
            if self.query:
                self.answer = yield from self._read(*self.query)
                self.query = None
            elif self.irq:
                status, data = yield from self._read(HM["host_status"], 2)
                if status >> 15:
                    self.host_out.append((status & 3, data))
            elif self.host_in:
                status, = yield from self._read(HM["host_status"], 1)
                if status >> 14 & 1:
                    tag, data = self.host_in.popleft()
                    yield from self._frame(frame_write(HM["host_in"] + tag, [data]))
            else:
                yield

    def load(self, image):
        assert not self.running, "one program per chip"
        if "REPLAY_EAGER" in os.environ:
            self.image = image                              # start at the first clock, with the queued words
        else:
            self._start(image)

    def _start(self, image):
        def run(steps):
            while True:
                try:
                    next(steps)
                except StopIteration as done:
                    return done.value
                self._clocks(1)
        now = self.ui_in, self.uio_in
        self.ui_in, self.uio_in = self.idle or now
        self._reset()
        self.irq, cycle = 0, self.cycle
        *setup, go = [(HM["irq_en"], [1 << 8]), *load_sequence(image)]
        for address, words in setup:
            run(self._frame(frame_write(address, words)))
        while self.host_in and run(self._read(HM["host_status"], 1))[0] >> 14 & 1:
            tag, data = self.host_in.popleft()
            run(self._frame(frame_write(HM["host_in"] + tag, [data])))
        run(self._frame(frame_write(*go)))
        self.ui_in, self.uio_in = now
        self.running, self.cycle = True, cycle

    def _reset(self):
        d = self.dut
        d.ena.value, d.loop0.value, d.rst_n.value = 1, 0, 0
        d.ui_drv.value, d.uio_in.value = self.ui_in & 0x8F | 0x10, self.uio_in
        for _ in range(10):
            tick()
        d.rst_n.value = 1
        for _ in range(5):
            tick()


def profiles():
    """Every kernel test that needs no pytest fixture, as (id, module, function, arguments)."""
    import pytest

    folder = ROOT / "tools/kernels/tests"
    sys.path.insert(0, str(folder))
    for path in sorted(folder.glob("test_*.py")):
        try:
            module = importlib.import_module(path.stem)
        except Exception:                                   # needs something this simulator run does not have
            continue
        for name, function in vars(module).items():
            if not name.startswith("test_") or getattr(function, "__module__", None) != path.stem:
                continue
            axes = []
            for mark in getattr(function, "pytestmark", []):
                if mark.name == "parametrize":
                    names, values = mark.args[:2]
                    names = [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)
                    values = [v.values if isinstance(v, type(pytest.param())) else v if len(names) > 1 else (v,)
                              for v in values]
                    axes.append([dict(zip(names, v)) for v in values])
            wanted = set(function.__code__.co_varnames[:function.__code__.co_argcount])
            for index, chosen in enumerate(itertools.product(*axes)):
                arguments = {key: value for part in chosen for key, value in part.items()}
                missing = wanted - set(arguments) - set((function.__kwdefaults__ or {}))
                if len(missing) <= len(function.__defaults__ or ()):
                    yield f"{path.stem}::{name}[{index}]", module, function, arguments


def one_per_program():
    """The first profile for each program: by its name among the parameters, else in the test's source."""
    import inspect
    import re

    programs, chosen = {path.stem for path in (ROOT / "programs").glob("*.trw")}, {}
    for name, _, function, arguments in profiles():
        used = {value for value in arguments.values() if isinstance(value, str)} & programs
        used = used or set(re.findall(r"[\"']([a-z0-9_]+)[\"']", inspect.getsource(function))) & programs
        for program in used:
            chosen.setdefault(program, name)
    return chosen


def install():
    """Put RtlChip under the test modules, before they are imported."""
    tripsim.Chip = RtlChip
    original = tripc.load
    tripc.load = lambda chip, image, *rest, **named: (
        chip.load(image) if isinstance(chip, RtlChip) else original(chip, image, *rest, **named))


if __name__ == "__main__":
    for program, name in sorted(one_per_program().items()):
        print(program, name)


@cocotb.test(skip="REPLAY_PROFILE" not in os.environ)
async def test_profile(dut):
    import greenlet                                         # the listing below runs without it
    install()
    RtlChip.dut = dut
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.rst_n.value = 0
    await FallingEdge(dut.clk)
    for name, _, function, arguments in profiles():
        if name == os.environ["REPLAY_PROFILE"]:
            edge = FallingEdge(dut.clk)
            test = greenlet.greenlet(lambda: function(**arguments))
            test.switch()                                   # returns at each tick, and when the test ends
            while not test.dead:
                await edge
                test.switch()
            return
    raise AssertionError("no such profile")
