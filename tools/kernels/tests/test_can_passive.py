"""Check passive Classical CAN firmware against independent serialized frames."""

import pytest

from kernels import load_program
from protomodels.can import frame_fields, stuff
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT


@pytest.mark.parametrize("period", [400, 100, 50])
def test_passive_standard_extended_and_bad_crc(period):
    chip = Chip(lanes=1)
    load_program(chip, "can_passive_rx", PERIOD=period)
    chip.settle_inputs(ui=1)
    frames = [
        (frame_fields(0x123, [0, 0xFF, 0x10]), TAG_EVENT),
        (frame_fields(0x1234567, [0x42, 0, 0x55], ext=True), TAG_EVENT),
        (frame_fields(0x321, [], rtr=True, dlc=8), TAG_EVENT),
        (frame_fields(0x234, [0x88]), TAG_ERR),
        (frame_fields(0x32, []), TAG_EVENT),
    ]
    frames[3][0][-1] ^= 1

    observed = []
    for fields, _ in frames:
        for bit in [1] * 16 + stuff(fields) + [1] * 16:
            chip.ui_in = bit
            for _ in range(period):
                chip.step()
                assert chip.outputs() == (0, 0, 0)
                while chip.host_out:
                    observed.append(chip.host_out.popleft())

    expected = []
    for fields, end_tag in frames:
        words = [int("".join(map(str, fields[i:i + 12])), 2) for i in range(0, len(fields), 12)]
        expected.extend((TAG_DATA, value) for value in words[:-1])
        expected.append((end_tag, words[-1]))
    assert observed == expected
