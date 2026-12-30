"""The board driver itself (tools/host/pynq_z2.py and partners.py) on the RTL.

The Xilinx blocks are register-level models written from their product guides. host_stream is the real RTL,
reached over AXI-Lite. `sleep` and `monotonic` follow simulated time.
"""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.simtime import get_sim_time
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer

from host import audio_codec, audio_sound, audio_spi, console, partners, pynq_z2, selftest, switching, volume, volume_monitor
from host.audio_codec import ADDRESS
from host.cec import quiet
from host.edid import edid
from protomodels.i2c_memory import MemoryController
from test_partners import PROGRAMS, Bench
from tripc import compile_file
from tripwire_spec import TAGS


class QuadSpiModel:
    def __init__(self, bench, pins, half_ns, poll_ns=0):
        self.d, self.half, self.poll_ns = bench.dut, half_ns, poll_ns
        self.cs, self.sck, self.mosi, self.miso = (getattr(bench.dut, pin) for pin in pins)
        self.tx, self.rx = [], []

    async def _shift(self, data):
        for byte in data:
            got = 0
            for bit in range(7, -1, -1):
                self.mosi.value = byte >> bit & 1
                await Timer(self.half, "ns")
                self.sck.value = 1
                got = got << 1 | int(self.miso.value)
                await Timer(self.half, "ns")
                self.sck.value = 0
            self.rx.append(got)

    @resume
    async def write(self, offset, value):
        if offset == pynq_z2.DTR:
            self.tx.append(value)
            assert len(self.tx) <= 256
        elif offset == pynq_z2.SSR:
            self.cs.value = value & 1
            await Timer(4 * self.half, "ns")
        elif offset == pynq_z2.CR:
            if value & 0x60:
                self.tx, self.rx = [], []
            if not value & 0x100:
                data, self.tx = self.tx, []                 # the block shifts on its own
                cocotb.start_soon(self._shift(data))
                if self.poll_ns == 0:
                    await Timer(16 * self.half * len(data), "ns")

    @resume
    async def read(self, offset):
        await Timer(max(1, self.poll_ns), "ns")
        return int(not self.rx) if offset == pynq_z2.SR else self.rx.pop(0)


class GpioModel:
    def __init__(self, dut):
        self.dut = dut

    @resume
    async def write(self, offset, value):
        assert offset == 0
        self.dut.control.value = value
        await Timer(200, "ns")

    @resume
    async def read(self, offset):
        await Timer(200, "ns")
        return int(self.dut.core.core_running.value) << 1 | int(self.dut.irq.value)


class StreamRegs:
    def __init__(self, bench):
        self.write, self.read = resume(bench.axi_write), resume(self._read)
        self.bench = bench

    async def _read(self, offset):
        await Timer(400, "ns")
        return await self.bench.axi_read(offset)


class UartModel:
    """UART Lite at the baud its divider really gives: 47.619 MHz / (16 * 26)."""

    BAUD = 47.619e6 / 416

    def __init__(self, bench):
        self.bench, self.rx, self.tx, self.framing = bench, [], [], False
        cocotb.start_soon(self._receive())
        cocotb.start_soon(self._send())

    async def _receive(self):
        while True:
            try:
                self.rx += await self.bench.uart_receive(1, self.BAUD)
            except AssertionError:
                self.framing = True
            assert len(self.rx) <= 16, "partner UART overrun"

    async def _send(self):
        while True:
            await Timer(1, "us")
            while self.tx:
                await self.bench.uart_send([self.tx.pop(0)], self.BAUD)

    def write(self, offset, value):
        if offset == 4:
            self.tx.append(value)
            assert len(self.tx) <= 16
        elif offset == 12:
            self.rx, self.framing = [], False

    @resume
    async def read(self, offset):
        await Timer(2, "us")
        return int(bool(self.rx)) | (not self.tx) << 2 | self.framing << 6 if offset == 8 else self.rx.pop(0)


class IicModel:
    """AXI IIC dynamic mode: 0x100 marks START, 0x200 marks STOP and, after a read address, the byte count."""

    def __init__(self, bench):
        self.bench, self.isr, self.rx, self.fifo, self.busy = bench, 0, [], [], False
        bench.quarter = 2500

    def write(self, offset, value):
        if offset == 0x40:
            self.fifo, self.isr, self.rx = [], 0, []
            self.bench.quarter = 2500
        elif offset == 0x140:
            self.bench.quarter = 625
        elif offset == 0x20:
            self.isr &= ~value
        elif offset == 0x108:
            self.fifo.append(value)
            if value & 0x200:
                self.busy = True
                self._start()

    @resume
    async def _start(self):
        cocotb.start_soon(self._go())

    async def _go(self):
        b, entries, self.fifo = self.bench, self.fifo, []
        reading = False
        for entry in entries:
            if entry & 0x100:
                await b.i2c_start()
                reading = bool(entry & 1)
            elif reading:
                count = entry & 0xFF
                for i in range(count):
                    self.rx.append(await b.i2c_read(ack=i + 1 < count))
                self.isr |= 2
                break
            if not await b.i2c_write(entry & 0xFF):
                self.isr |= 2
                break
        await b.i2c_stop()
        self.busy = False

    @resume
    async def read(self, offset):
        await Timer(18, "us")                               # as slow as Python on the board
        if offset == 0x104:
            return int(self.busy) << 2 | int(not self.rx) << 6 | int(not self.fifo) << 7
        return self.isr if offset == 0x20 else self.rx.pop(0)


async def drive(dut, function, *args, pause=1.0, **kwargs):
    """Build a Board on the RTL and run blocking driver code in a thread. `pause` scales every sleep."""
    bench = Bench(dut)
    cocotb.start_soon(Clock(dut.clk50, 20, unit="ns").start())
    cocotb.start_soon(Clock(dut.clk_peer, 21, unit="ns").start())
    for name, idle in dict(axi_rst_n=0, control=0, spi_cs_n=1, spi_sck=0, spi_mosi=0, uart_txd=1, peer_sck=0,
                           peer_mosi=0, peer_cs_n=1, iic_sda_low=0, iic_scl_low=0, awaddr=0, araddr=0, awvalid=0,
                           wvalid=0, arvalid=0, wdata=0, wired=int(not kwargs.get("inside", True))).items():
        getattr(dut, name).value = idle
    await ClockCycles(dut.clk50, 10)
    dut.axi_rst_n.value = 1
    await FallingEdge(dut.clk50)
    host = QuadSpiModel(bench, ("spi_cs_n", "spi_sck", "spi_mosi", "spi_miso"), 80)
    peer = QuadSpiModel(bench, ("peer_cs_n", "peer_sck", "peer_mosi", "peer_miso"), 2688, 2000)

    @resume
    async def sleep(seconds):
        await Timer(max(1, round(seconds * pause * 1e9)), "ns")

    now = lambda: get_sim_time("ns") * 1e-9
    for module in (pynq_z2, partners, audio_codec, audio_sound, audio_spi, console, volume, volume_monitor, switching):
        module.sleep, module.monotonic = sleep, now
    generator = random.Random(1)
    partners.os = audio_codec.os = console.os = volume.os = volume_monitor.os = type("Os", (), {"urandom": staticmethod(generator.randbytes)})

    def body():
        board = pynq_z2.Board(host, GpioModel(dut), StreamRegs(bench))
        board.spi = pynq_z2.QuadSpi(peer)
        board.uart, board.i2c = uart, partners.I2cController(IicModel(bench))
        dut._log.info(function(board, *args, **kwargs))
    uart = partners.Uart(UartModel(bench))
    await bridge(body)()


@cocotb.test()
async def driver_uart(dut):
    await drive(dut, partners.uart, blocks=2)


@cocotb.test()
async def driver_spi_target(dut):
    await drive(dut, partners.spi_target, rounds=1)


@cocotb.test()
async def driver_spi_controller(dut):
    await drive(dut, partners.spi_controller)


@cocotb.test()
async def driver_i2c_controller(dut):
    partners.range = lambda *a: range(0, 32, 32) if a == (0, 256, 32) else range(*a)
    await drive(dut, partners.i2c_controller, stretch=True, period=130)


@cocotb.test()
@cocotb.parametrize(fast=[True, False])
async def driver_i2c_target(dut, fast):
    partners.range = lambda *a: range(0, 64, 32) if a == (0, 256, 32) else range(*a)
    await drive(dut, partners.i2c_target, fast=fast)


@cocotb.test()
@cocotb.parametrize(inside=[True, False])
async def driver_together(dut, inside):
    await drive(dut, partners.together, inside=inside, rounds=3)


@cocotb.test()
async def driver_three_at_once(dut):
    await drive(dut, partners.three_at_once, rounds=2)


@cocotb.test()
@cocotb.parametrize(period=[500, 130])
async def driver_audio_registers(dut, period):
    """The audio chip's registers at 100 kHz and near 400 kHz, with the I2C limits of its data sheet."""
    await drive(dut, audio_codec.registers, pause=0.05, period=period, rounds=2, addresses=range(0x3A, 0x3D), reads=5)
    assert dut.codec.starts.value > 25
    assert dut.codec.timing_errors.value == 0


@cocotb.test()
async def driver_audio_needs_clock(dut):
    await drive(dut, audio_codec.needs_clock, pause=0.05, period=130, reads=8)
    assert dut.codec.timing_errors.value == 0


@cocotb.test()
@cocotb.parametrize(index=[0, 1, 2, 3, 4])
async def driver_audio_finds(dut, index):
    """Each fault in the audio chip's model must make the test fail."""
    fault = ["sticky_bit", "no_ack", "never_locks", "locks_without_clock", "stuck_locked"][index]
    getattr(dut.codec, f"fault_{fault}").value = 1
    test = audio_codec.needs_clock if fault == "locks_without_clock" else audio_codec.registers
    options = dict(reads=8) if fault == "locks_without_clock" else dict(rounds=1, addresses=[ADDRESS], reads=8)
    try:
        await drive(dut, test, pause=0.05, period=130, **options)
    except AssertionError as error:
        dut._log.info(f"found: {error}")
        return
    raise RuntimeError(f"{fault} was not noticed")


@cocotb.test()
async def driver_audio_sound(dut):
    """Samples reach the audio chip's DACs, in the right ear and at a steady rate, and its ADC samples come back."""
    words = [random.Random(2).randrange(1 << 16) for _ in range(48)]
    results = []
    await drive(dut, lambda board: results.append(audio_sound.play(board, words, reads=8)), pause=0.05)
    codec = dut.codec
    heard = [int(codec.heard[i].value) for i in range(codec.count.value)]
    # The first word can be lost, because the audio chip looks for a change of the left/right clock.
    pairs = [(i & 1) << 16 | word for i, word in enumerate(words)]
    assert len(heard) >= len(words) - 2 and heard == pairs[len(pairs) - len(heard):], (heard, pairs)
    assert codec.rate_errors.value == 0 and codec.conflicts.value == 0 and codec.timing_errors.value == 0
    received, _, _ = results[0]
    assert received == [0xC000 + i for i in range(len(words))], received
    changed = {i: int(codec.r[i].value) for i in range(8, 256) if codec.r[i].value != 0}
    assert changed == {0x2D: 0xAA, 0x2F: 0xAA, 0x36: 3, 0xEB: 1}, changed


@cocotb.test()
async def driver_audio_sound_refuses(dut):
    """If the audio chip drives the clock wires itself, ours must stay off."""
    dut.codec.fault_master.value = 1
    try:
        await drive(dut, lambda board: audio_sound.play(board, [1, 2], reads=8), pause=0.05)
    except AssertionError as error:
        assert "0x4015" in str(error), error
        assert dut.codec.conflicts.value == 0 and dut.codec.timing_errors.value == 0
        return
    raise RuntimeError("it did not notice")


@cocotb.test()
async def driver_selftest(dut):
    """The no-partner checks. The pads are pulled up, so uio0 reads back what the chip drives."""
    def tests(board):
        board.connect()
        return [selftest.uart(board, b"\x00\x55\xaa\xff"), selftest.spi(board, b"\x01\x80\x3c"),
                selftest.i2c(board, period=500)]
    await drive(dut, tests)


@cocotb.test()
async def driver_tv_screen(dut):
    """TRIPWIRE writes on the TV screen with the UART firmware, then the CEC firmware keeps the text there."""
    def body(board):
        uart, cec = (compile_file(PROGRAMS / f"{name}.trw", {})[0] for name in ("uart", "hdmi_cec"))
        board.connect("tv")
        assert dut.screen_on.value == 0
        assert board.write_screen("Hi you", uart)
        board.load(cec)
        board.push(quiet(1), TAGS["CTRL"])                  # and the chip still talks on the TV's wire
        return "ok"

    await drive(dut, body)
    text = dut.screen.text
    row = "".join(chr(32 + int(text[2 * 32 + column].value)) for column in range(20))
    assert row == "       HI YOU       " and dut.screen_on.value == 1, row
    assert not any(int(text[i].value) for i in range(256) if not 64 <= i < 84)


@cocotb.test()
async def driver_audio_spi(dut):
    """The audio chip over SPI: it changes from I2C, its start values are right, and random bytes come back."""
    await drive(dut, audio_spi.registers, pause=0.05, rounds=2, reads=24)
    assert dut.codec.spi.value == 1 and dut.codec.spi_transfers.value > 30 and dut.codec.starts.value == 0
    assert dut.codec.timing_errors.value == 0 and dut.codec.conflicts.value == 0


@cocotb.test()
async def driver_audio_spi_music(dut):
    """Volume changes over SPI while samples play over I2S, with the sound clocks from the audio chip."""
    rng, said, middle = random.Random(3), [], []
    words = [rng.randrange(1, 1 << 16) for _ in range(400)]

    def body(board):
        player = audio_spi.Player(board, words, reads=24, fill=16)
        player.open()
        for name in ("play", "left", "louder"):
            player.handle(name)
            middle.append((player.codec.music.sent, player.codec.transactions))
        while not player.codec.music.done() or board.fifo.queued():
            player.codec.music.feed()
        said.extend(player.feed.items)
        pynq_z2.sleep(0.04)                                 # 2 ms: the chip still holds up to 32 samples, 1 ms
        volumes = [player.codec.read(register)[0] for register in audio_sound.HEADPHONES]
        player.close()
        return volumes

    results = []
    await drive(dut, lambda board: results.append(body(board)), pause=0.05)
    codec = dut.codec
    heard = [int(codec.heard[i].value) for i in range(codec.count.value)]
    pairs = [(i & 1) << 16 | word for i, word in enumerate(words)]
    wrong = [i for i, (a, b) in enumerate(zip(heard, pairs)) if a != b]
    assert len(heard) >= len(pairs) and not wrong, (len(heard), wrong[:8], middle)      # also no silence in between
    assert results == [[57 - 24 << 2 | 3, 57 - 24 << 2 | 1]], results
    # Eight SPI messages went out between samples, not before or after the music.
    assert 0 < middle[0][0] < middle[2][0] < len(words) and middle[2][1] - middle[0][1] == 8, middle
    assert len(said) == 7 and all(item["good"] for item in said), said
    assert codec.rate_errors.value == 0 and codec.conflicts.value == 0 and codec.timing_errors.value == 0


@cocotb.test()
async def driver_console(dut):
    """The byte mover of the Linux terminal: random bytes both ways at once, a stop in reset, and again."""
    def body(board):
        link = console.Link(board)
        for _ in range(2):
            link.start()
            console.random_bytes(link, 40, timeout=0.005)
            board.hold()
            pynq_z2.sleep(0.0005)
        assert link.to_linux == link.to_laptop == 80

    await drive(dut, body, pause=0.05)


@cocotb.test()
async def driver_volume(dut):
    """Random keys over UART change the audio chip's volume over I2C, and every new value comes back over SPI."""
    said = []
    await drive(dut, lambda board: said.append(volume.test(board, count=40, reads=8)), pause=0.05)
    dut._log.info(said[0])
    assert "UART 40," in said[0] and "In 0 of" not in said[0]
    assert dut.codec.timing_errors.value == 0 and dut.codec.conflicts.value == 0 and dut.codec.spi.value == 0


@cocotb.test()
@cocotb.parametrize(seed=[1, 2, 3])
async def driver_switching(dut, seed):
    """Programs loaded one over the other without a reset (ARCHITECTURE H2a), each stopped in the middle of something."""
    said, low = [], []
    images = {name: compile_file(PROGRAMS / f"{name}.trw", {})[0] for name in ("uart", "spi_controller", "i2c_controller", "can")}
    tests = [lambda b: selftest.uart(b, b"\x00\x55\xaa\xff", 1000000), lambda b: selftest.spi(b, b"\x01\x80\x3c"),
             lambda b: selftest.i2c(b, period=130), lambda b: partners.spi_controller(b, period=24)]

    async def watch():
        await ClockCycles(dut.clk50, 100_000)
        while True:
            await FallingEdge(dut.core.core_running)
            low.append(get_sim_time("us"))
    cocotb.start_soon(watch())
    await drive(dut, lambda board: switching.run(board, 2, seed, tests=tests, programs=images, say=said.append), pause=0.1)
    dut._log.info(f"{said}, resets {low}")
    assert said[-1].startswith("2 of 2") and not low, (said, low)


@cocotb.test()
async def driver_volume_monitor(dut):
    """The test of the volume monitor: the board's I2C controller reads the name, then the audio chip gets the volumes."""
    said = []
    await drive(dut, lambda board: said.append(volume_monitor.test(board, count=24, rounds=1, reads=24)), pause=0.05)
    dut._log.info(said[0])
    assert dut.codec.spi.value == 1 and dut.codec.starts.value == 0 and dut.hdmi_hpd.value == 0
    assert dut.codec.timing_errors.value == 0 and dut.codec.conflicts.value == 0


@cocotb.test()
async def driver_volume_monitor_laptop(dut):
    """A PC at the HDMI input reads the new name while letters arrive and SPI messages go to the audio chip."""
    got, results = [], []

    async def computer():
        await RisingEdge(dut.hdmi_hpd)
        pc, transfers = MemoryController(500), int(dut.codec.spi_transfers.value)
        pc.idle(200)
        pc.random_read(0x50, 72, 56)
        while not pc.done():
            await FallingEdge(dut.clk50)
            wires = int(dut.ddc.value)
            scl, sda = pc.step(wires >> 1, wires & 1)
            dut.pc_ddc_low.value = (1 - scl) << 1 | (1 - sda)
        got.extend(entry[1] for entry in pc.log if entry[0] == "R")
        results.append(int(dut.codec.spi_transfers.value) - transfers)

    def body(board):
        remote = volume_monitor.Remote(board, reads=24)
        remote.open()
        remote.press(b"++-+")
        results.append(remote.replug())
        assert remote.name() == "VOLUME 15"
        return remote.close()

    task = cocotb.start_soon(computer())
    await drive(dut, lambda board: results.append(body(board)), pause=0.05)
    await task
    assert got == edid("VOLUME 15", "TRIPWIRE")[72:], bytes(got)
    during, read, found = (next(x for x in results if type(x) is kind) for kind in (int, bool, list))
    assert during > 20 and read and found == [0x7F] * 2, results
    assert dut.codec.timing_errors.value == 0 and dut.codec.conflicts.value == 0
