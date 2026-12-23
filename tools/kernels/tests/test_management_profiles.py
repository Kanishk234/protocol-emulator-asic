"""Pin-level peers for the JTAG IDCODE and Ethernet PHY management examples."""

from kernels import load_program
from protomodels.jtag import JTAGTarget
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT


def test_jtag_idcode_single_command_from_unknown_state():
    chip = Chip(lanes=1)
    load_program(chip, "jtag_idcode")
    target = JTAGTarget(idcode=0xDEADBEEF)
    target.state = "PIR"
    chip.host_push(0, tag=TAG_EVENT)
    chip.host_push(0, tag=TAG_EVENT)

    for _ in range(10_000):
        outputs = chip.outputs()[0]
        chip.ui_in = target.step(outputs & 1, (outputs >> 1) & 1, (outputs >> 2) & 1)
        chip.step()

    assert list(chip.host_out) == [(TAG_DATA, 0xBEEF), (TAG_DATA, 0xDEAD)] * 2
    assert target.state == "RTI"


def test_mdio_reads_and_missing_phy_recovery():
    chip = Chip(lanes=1)
    load_program(chip, "mdio_clause22_read")
    requests = [(1, 2, 0x280E), (31, 7, None), (3, 17, 0xBEEF)]
    for address, register, _ in requests:
        chip.host_push((address << 5) | register)

    bits = []
    previous_clock = 0
    peer_low = False
    for _ in range(24_000):
        clock, output, enable = chip.outputs()
        mdc = clock & 1
        request_index, bit_index = divmod(len(bits), 64)
        if previous_clock and not mdc:
            value = requests[request_index][2] if request_index < len(requests) else None
            peer_low = value is not None and (
                bit_index == 47 or
                (bit_index >= 48 and ((value >> (63 - bit_index)) & 1) == 0)
            )
        station_low = bool(enable & 1)
        assert not station_low or not output & 1
        wire = int(not (station_low or peer_low))
        if mdc and not previous_clock:
            if bit_index >= 46:
                assert not station_low, f"station drives MDIO at read bit {bit_index}"
            bits.append(wire)
        chip.uio_in = wire
        previous_clock = mdc
        chip.step()

    # The station's first 46 samples end at the register address.
    expected = []
    for address, register, value in requests:
        header = (0b0110 << 10) | (address << 5) | register
        expected.extend([1] * 32)
        expected.extend((header >> bit) & 1 for bit in range(13, -1, -1))
        expected.extend([1, int(value is None)])
        expected.extend(((0xFFFF if value is None else value) >> bit) & 1 for bit in range(15, -1, -1))
    assert bits == expected
    error_header = 0x6003 | (31 << 7) | (7 << 2)
    assert list(chip.host_out) == [(TAG_DATA, 0x280E), (TAG_ERR, error_header), (TAG_DATA, 0xBEEF)]
