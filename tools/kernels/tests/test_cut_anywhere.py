"""A message is cut off or disturbed, at every bit or at many places. The next message must work, and a broken one with a
checksum must not count as good.

I²C has the same in test_i2c_recovery.py, PS/2 in test_ps2.py. The start of the chip inside a message is in test_start_in_traffic.py."""

import pytest

from kernels import load_program, spi_target
from protomodels import ethernet, hdlc, uart
from protomodels.can import CANNode, frame_line_bits
from protomodels.spi import SPIController
from protomodels.usb import J, SE0, USBLSHost, line_states
from test_can import Bus, frame_clocks, make, send
from test_can_errors import host_frames, ref_frames
from test_start_in_traffic import listen
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT

PARTS = pytest.mark.parametrize("part", range(4))
BIT = 100                                        # CAN: 500 kbit/s


class Disturbed(Bus):
    """The level is wrong from clock `at` after the first start of a frame, for `clocks` clocks. `chip_only`: the other
    node sees the right one."""

    def __init__(self, chip, node, at, clocks, level, chip_only):
        super().__init__(chip, [node])
        self.at, self.clocks, self.wrong, self.chip_only, self.start = at, clocks, level, chip_only, None

    def run(self, clocks):
        node = self.nodes[0]
        for _ in range(int(clocks)):
            self.level = self.chip.outputs()[0] & node.drive & 1
            if self.start is None and self.level == 0:
                self.start = 0
            seen = self.level
            if self.start is not None:
                if self.at <= self.start < self.at + self.clocks:
                    seen = 1 - self.level if self.wrong is None else self.wrong
                self.start += 1
            self.hist.append(seen)
            self.chip.ui_in = self.hist.pop(0)
            self.chip.step()
            node.step(self.level if self.chip_only else seen)
            while self.chip.host_out:
                self.got.append(self.chip.host_out.popleft())


@pytest.mark.parametrize("phase", [0, 50])
@PARTS
def test_can_our_frame(phase, part):
    """A dominant disturbance of one bit in our frame, while a second frame waits. A third one is sent later. Each frame
    that starts gets a result, and the third one arrives."""
    data = [0xF0]
    for bit in range(1, len(frame_line_bits(0x100, data)) + 12)[part::4]:
        chip, node = make(BIT), CANNode(BIT)
        bus = Disturbed(chip, node, bit * BIT + phase, BIT, 0, chip_only=False)
        bus.run(12 * BIT)
        send(chip, 0x100, data)
        send(chip, 0x155, [0x5A])
        bus.run(2 * frame_clocks(BIT, 1) + 60 * BIT)
        send(chip, 0x2AA, [0xC3])
        bus.run(frame_clocks(BIT, 1) + 40 * BIT)
        status = [value for tag, value in bus.got if tag == TAG_EVENT and value & 0x8000]
        assert status.count(0x9001) == 3, (bit, status)
        assert ref_frames(node)[-1] == (0x2AA, False, False, 1, [0xC3]), (bit, status)


@pytest.mark.parametrize("phase", [0, 50])
@PARTS
def test_can_their_frame(phase, part):
    """One bit of a received frame is wrong, and only the chip sees it. It reports the frame as bad and makes the sender
    repeat it. In the end the host has the frame and the one after it, and nothing else that looks good."""
    data = [0xF0, 0x55]
    frames = [(0x123, False, False, 2, data, True), (0x2AA, False, False, 1, [0xC3], True)]
    for bit in range(len(frame_line_bits(0x123, data)) - 1)[part::4]:
        chip, node = make(BIT), CANNode(BIT)
        bus = Disturbed(chip, node, bit * BIT + phase, BIT, None, chip_only=True)
        bus.run(12 * BIT)
        node.queue(0x123, data)
        node.queue(0x2AA, [0xC3])
        bus.run(4 * frame_clocks(BIT, 2) + 80 * BIT)
        good = [frame for frame in host_frames(bus.got) if frame[-1]]
        assert good in (frames, frames[:1] + frames), (bit, bus.got)


@pytest.mark.parametrize("end", ["abort", "flag"])
@PARTS
def test_hdlc(end, part):
    """The frame stops after any bit, with an abort (ones) or at once with the flag of the next frame."""
    def body(data):
        fcs = hdlc.fcs16(data) ^ 0xFFFF
        data = [*data, fcs & 0xFF, fcs >> 8]
        return data, hdlc.stuff(hdlc.bits_of(data))

    first, second = body([0x7E, 0xFF, 0x12, 0xF8]), body([0x3C, 0xFE])
    want = [(TAG_DATA, byte) for byte in second[0]] + [(TAG_EVENT, 0)]
    for cut in range(1, len(first[1]))[part::4]:
        line = [1] * 12 + hdlc.FLAG + first[1][:cut] + ([1] * 8 if end == "abort" else []) + hdlc.FLAG
        line += second[1] + hdlc.FLAG + [1] * 12
        got = listen("hdlc", [level for level in line for _ in range(50)], dict(BAUD=1_000_000))
        assert got[-len(want):] == want, (cut, got)
        assert all(tag != TAG_EVENT for tag, _ in got[:-1]), (cut, got)


@pytest.mark.parametrize("end", ["idle", "SE0"])
@pytest.mark.parametrize("packet", [0, 1])
@PARTS
def test_usb_device(packet, end, part):
    """The token (packet 0) or the data (1) of a SETUP stops after any bit: the line goes idle, or the end of a packet
    comes too early. The device does not answer it, and then it answers the repeated request."""
    class Host(USBLSHost):
        sent, cut = 0, None

        def _send(self, data):
            if self.sent != packet:
                self.sent += 1
                yield from super()._send(data)
                return
            self.sent += 1
            states = line_states(data)[:self.cut] + ([SE0, SE0, J] if end == "SE0" else [J])
            time, self.oe = 0.0, 1
            for state in states:
                self.drive = state
                clocks = round(time + self.T) - round(time)
                time += self.T
                yield from self._wait(clocks)
            self.oe, self.drive, self._eop_end = 0, J, self._t

    description = [0x12, 0x01, 0x10, 0x01, 0, 0, 0, 0x08, 0x34, 0x12, 0x78, 0x56, 0, 1, 0, 0, 0, 1]
    for cut in range(1, [32, 96][packet], [2, 5][packet])[part::4]:
        chip, host, line = Chip(lanes=1), Host(), (0, 1)
        chip.settle_inputs(uio=0xFD)
        load_program(chip, "usb_ls")
        host.cut = cut
        host.get_descriptor(0, 64)
        for _ in range(int(1500 * host.T)):
            _, outputs, enables = chip.outputs()
            answers = enables & 1
            assert not (answers and host.oe), cut
            line = host.drive if host.oe else (outputs >> 1 & 1, outputs & 1) if answers else (0, 1)
            chip.uio_in = 0xFC | line[0] << 1 | line[1]
            chip.step()
            host.step(*line)
            if host.results:
                break
        assert host.results == [("get", 0, description)], (cut, host.log)


@PARTS
def test_spi_target(part):
    """CS rises after any bit. The bytes before it arrive, the rest of a byte does not, and the next transfer is right."""
    first, second, answer = [0xA5, 0x01, 0xFE], [0x55, 0x3C], [0x5A, 0x0F]
    for bits in range(1, 24)[part::4]:
        ctrl, chip, got, pushed, levels = SPIController(25, gap=100, tcss=4), Chip(lanes=1), [], False, (0, 0, 1)
        ctrl.transfer(first, bits=bits)
        ctrl.transfer(second)
        chip.settle_inputs(ui=4)
        spi_target.load(chip, mosi=0, sck=1, cs=2, miso=0)
        for clock in range(10_000):
            _, outputs, enables = chip.outputs()
            chip.ui_in = levels[1] | levels[0] << 1 | levels[2] << 2
            chip.step()
            if ctrl.results and not pushed:
                pushed = True
                for byte in answer:
                    chip.host_push(byte)
            levels = ctrl.step(outputs & 1 if enables & 1 else 1)
            if ctrl.done():
                break
        chip.run_for(30)
        got = [value for tag, value in chip.host_out if tag == TAG_DATA]
        assert ctrl.results[1] == answer, (bits, ctrl.results)
        assert got == first[:bits // 8] + second, (bits, got)


@PARTS
def test_uart(part):
    """The line falls low at any time, for any length, also inside a byte. After one pause the bytes are right."""
    bit, message = 50, b"\x12\x00\xfe\x81"
    line = uart.encode(b"\x55\xf0", bit)[:20 * bit]
    for case in range(120)[part::4]:
        at, clocks = case * 8, 1 + case * 37 % 1200
        levels = [1] * bit + line + [1] * 300
        levels[bit + at:bit + at + clocks] = [0] * clocks
        got = listen("uart", levels + [1] * 11 * bit + uart.encode(message, bit), dict(BAUD=1_000_000))
        assert got[-len(message):] == [(TAG_DATA, byte) for byte in message], (at, clocks, got)


@PARTS
def test_ethernet(part):
    """A frame ends after any half bit. It is never reported as good. The program needs up to 0.6 ms to work through it,
    and the next frame after that is good."""
    first, second = (ethernet.cells(ethernet.frame(bytes(range(start, start + 60)))) for start in (0, 100))
    for cut in range(20, len(first) - 1, 47)[part::4]:
        line = [0] * 480
        for cells in (first[:cut] + [1] * 6, second + [1] * 6):
            line += [cells[int(clock / 2.5)] for clock in range(int(len(cells) * 2.5))] + [0] * 30_000
        got = listen("eth10_rx_crc", line, {}, tail=30_000)
        while got and got[0][0] == TAG_ERR:
            got.pop(0)
        assert got[:1] == [(TAG_EVENT, len(got) - 1)], (cut, got[:3])
        assert bytes(value for _, value in got[1:]).startswith(bytes(range(100, 160))), cut
