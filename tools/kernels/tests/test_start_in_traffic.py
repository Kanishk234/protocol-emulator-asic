"""The chip starts while the other side is already talking. The first message that begins after the start must arrive
whole, and nothing that looks like a good message may come before it.

Nearly every other test starts on a quiet line. That is why BUGS #210 stayed hidden for so long."""

import pytest

from kernels import load_program, spi_target
from protomodels import can, ethernet, hdlc, uart
from protomodels.i2c_memory import MemoryController
from protomodels.spi import SPIController
from protomodels.usb import USBLSHost
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT


def listen(program, levels, params, tail=2000):
    """Load the program, then play the line on ui0, one level per clock. Returns what the host got."""
    chip, got = Chip(lanes=1), []
    chip.settle_inputs(ui=levels[0])
    load_program(chip, program, **params)
    for level in levels + [levels[-1]] * tail:
        chip.ui_in = level
        chip.step()
        while chip.host_out:
            got.append(chip.host_out.popleft())
    return got


def spread(first, last, count):
    """`count` start clocks from first to last. The step is no divisor of a bit, so all phases of a bit occur."""
    return [first + (last - first) * i // (count - 1) for i in range(count)]


@pytest.mark.parametrize("part", range(4))
def test_uart(part):
    """Bytes without a pause. After one pause of 11 bits all of them are right."""
    bit, first, second = 50, b"\x55\x00\xff\xa0\x0f", b"\x12\x00\xfe\x81"
    before = uart.encode(first, bit)[:len(first) * 10 * bit]
    line = before + [1] * 11 * bit + uart.encode(second, bit)
    for start in spread(0, len(before) - 1, 60)[part::4]:
        got = listen("uart", line[start:], dict(BAUD=1_000_000))
        assert got[-len(second):] == [(TAG_DATA, byte) for byte in second], start


CAN_FRAMES = [(0x123, [0, 0xFF, 0x10]), (0x7FF, [0xFF] * 4), (0x000, [0] * 3), (0x2AA, [0x55, 0xAA])]


@pytest.mark.parametrize("part", range(4))
def test_can(part):
    """Frames with the shortest legal space: 11 recessive bits from the end of the ACK to the next start."""
    bit, line, starts, words = 50, [], [], []
    for identifier, data in CAN_FRAMES:
        fields = can.frame_fields(identifier, data)
        starts.append(len(line))
        line += can.stuff(fields) + [1, 0] + [1] * 11
        chunks = [int("".join(map(str, fields[i:i + 12])), 2) for i in range(0, len(fields), 12)]
        words.append([(TAG_DATA, word) for word in chunks[:-1]] + [(TAG_EVENT, chunks[-1])])
    levels = [level for level in line for _ in range(bit)]
    for start in spread(0, starts[-1] * bit, 80)[part::4]:
        got = listen("can_passive_rx", levels[start:], dict(PERIOD=bit))
        surely = [i for i, sof in enumerate(starts) if start <= (sof - 12) * bit]
        perhaps = [i for i, sof in enumerate(starts) if start <= (sof - 10) * bit]
        assert got in [sum((words[i] for i in frames), []) for frames in (surely, perhaps)], start


@pytest.mark.parametrize("part", range(4))
@pytest.mark.parametrize("flags", [1, 2])
def test_hdlc(flags, part):
    """Flags without a pause between the frames, or one flag that ends a frame and opens the next."""
    bit, line, opens, words = 50, [], [], []
    for data in ([0x12, 0x34], [0xFF, 0x7E, 0x7D], [0x00, 0xFC], [0xBC]):
        fcs = hdlc.fcs16(data) ^ 0xFFFF
        data = [*data, fcs & 0xFF, fcs >> 8]
        line += hdlc.FLAG * flags
        opens.append(len(line) - 8)
        line += hdlc.stuff(hdlc.bits_of(data))
        words.append([(TAG_DATA, byte) for byte in data] + [(TAG_EVENT, 0)])
    line += hdlc.FLAG * 2 + [1] * 20
    levels = [level for level in line for _ in range(bit)]
    for start in spread(0, opens[-1] * bit, 60)[part::4]:
        got = listen("hdlc", levels[start:], dict(BAUD=1_000_000))
        surely = [i for i, flag in enumerate(opens) if start <= flag * bit]
        perhaps = [i for i, flag in enumerate(opens) if start <= (flag + 2) * bit]
        assert got in [sum((words[i] for i in frames), []) for frames in (surely, perhaps)], start


@pytest.mark.parametrize("part", range(4))
def test_ethernet(part):
    """The start is inside a frame. That frame may be reported as damaged, never as good. The next one is good."""
    cell, gap = ethernet_clocks()
    bodies = [bytes(range(60)), bytes([0xAA, 0x55, 0xFF] * 20)]
    line, ends = [0] * gap, []
    for body in bodies:
        cells = ethernet.cells(ethernet.frame(body)) + [1] * 6
        line += [cells[int(clock / cell)] for clock in range(int(len(cells) * cell))]
        ends.append(len(line))
        line += [0] * gap
    for start in spread(gap + 900, ends[0], 24)[part::4]:         # after the preamble of the first frame
        got = listen("eth10_rx_crc", line[start:], {}, tail=30_000)
        while got and got[0][0] == TAG_ERR:
            got.pop(0)
        assert got[:1] == [(TAG_EVENT, len(got) - 1)] and bytes(value for _, value in got[1:]).startswith(bodies[1]), start


def ethernet_clocks():
    """Clocks per half bit and between two frames, at 50 MHz."""
    return 2.5, 480


@pytest.mark.parametrize("address", [0x50, 0x33])
@pytest.mark.parametrize("part", range(4))
def test_i2c_target(part, address):
    """The controller is writing to another device, or to the one that was there before. The data looks like our
    address. Without a START the chip must leave the bus alone, and then it answers the next transaction."""
    period = 125
    whole = 9 * 6 * period
    for start in spread(period // 2, whole - period, 28)[part::4]:
        ctrl, chip = MemoryController(period, 60), None
        ctrl.write(address, [0xA0, 0xA1, 0x00, 0xA0, 0xFF])
        ctrl.idle(4 * period)
        ctrl.write(0x50, [0x10, 0xC3, 0x5A])
        ctrl.random_read(0x50, 0x10, 2)
        for clock in range(60 * 9 * period):
            foreign = ctrl._ack_window is not None and len(ctrl.ack_records) < 6
            drives = 0
            if chip:
                _, outputs, enables = chip.outputs()
                assert not enables >> 1 & ~outputs >> 1 & 1 or len(ctrl.ack_records) >= 6, "it stretches a foreign clock"
                drives = enables & ~outputs & 1
                assert not (drives and len(ctrl.ack_records) < 6), (start, clock)
            scl = int(ctrl.scl and not (chip and enables >> 1 & ~outputs >> 1 & 1))
            sda = int(ctrl.sda and not drives and not foreign)
            if clock == start:
                chip = Chip(lanes=2)
                chip.settle_inputs(uio=0xFC | scl << 1 | sda)
                load_program(chip, "i2c_target_eeprom", ADDR=0x50)
            if chip:
                chip.uio_in = 0xFC | scl << 1 | sda
                chip.step()
            ctrl.step(scl, sda)
            if ctrl.done():
                break
        assert ctrl.done(), start
        assert [entry[1] for entry in ctrl.log if entry[0] == "R"] == [0xC3, 0x5A], start
        assert all(record["acked"] for record in ctrl.ack_records), start


@pytest.mark.parametrize("part", range(4))
def test_spi_target(part):
    """CS is low already. The next transfer is right in both directions."""
    half, first, second, answer = 25, [0x01, 0xA5, 0x80, 0xFF], [0x55, 0x3C], [0x5A, 0x0F]
    for start in spread(110, 100 + 4 * 16 * half, 40)[part::4]:
        ctrl, chip, got, pushed = SPIController(half, gap=100, tcss=4), None, [], False
        ctrl.transfer(first)
        ctrl.transfer(second)
        levels = (0, 0, 1)
        for clock in range(20_000):
            ui, miso = levels[1] | levels[0] << 1 | levels[2] << 2, 1
            if clock == start:
                chip = Chip(lanes=1)
                chip.settle_inputs(ui=ui)
                spi_target.load(chip, mosi=0, sck=1, cs=2, miso=0)
            if chip:
                _, outputs, enables = chip.outputs()
                miso = outputs & 1 if enables & 1 else 1
                chip.ui_in = ui
                chip.step()
                if ctrl.results and not pushed:
                    assert not got or got[-1][0] != TAG_EVENT or len(got) <= 5
                    pushed, before = True, len(got)
                    for byte in answer:
                        chip.host_push(byte)
                got += chip.host_out
                chip.host_out.clear()
            levels = ctrl.step(miso)
            if ctrl.done() and clock > start:
                break
        for _ in range(30):
            chip.step()
        got += chip.host_out
        assert ctrl.results[1] == answer, (start, ctrl.results)
        data = [value for tag, value in got if tag == TAG_DATA]
        assert data[-len(second):] == second, (start, got)
        assert before <= len(got) - len(second)


@pytest.mark.parametrize("part", range(4))
def test_usb_device(part):
    """The host is talking to another device. The chip stays silent, and then it answers."""
    bit = 50e6 / 1.5e6
    description = [0x12, 0x01, 0x10, 0x01, 0, 0, 0, 0x08, 0x34, 0x12, 0x78, 0x56, 0, 1, 0, 0, 0, 1]
    for start in spread(40, int(130 * bit), 24)[part::4]:
        host, chip, line = USBLSHost(), None, (0, 1)
        host.get_descriptor(7, 64)
        host.get_descriptor(0, 64)
        for clock in range(int(1400 * bit)):
            answers = 0
            if clock == start:
                chip = Chip(lanes=1)
                chip.settle_inputs(uio=0xFC | line[0] << 1 | line[1])
                load_program(chip, "usb_ls")
            if chip:
                _, outputs, enables = chip.outputs()
                answers = enables & 1
                assert not (answers and (host.oe or not host.results)), (start, clock)
            line = host.drive if host.oe else (outputs >> 1 & 1, outputs & 1) if answers else (0, 1)
            if chip:
                chip.uio_in = 0xFC | line[0] << 1 | line[1]
                chip.step()
            host.step(*line)
        assert host.results[:2] == [("get", 7, None), ("get", 0, description)], start
