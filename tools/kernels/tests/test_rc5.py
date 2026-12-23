"""Check the carrier envelope at the IR output against the RC-5 bit format."""

from kernels import load_program
from tripsim import Chip


def test_rc5_carrier_and_payload():
    chip = Chip(lanes=1)
    load_program(chip, "ir_rc5_tx")
    payload = (1 << 11) | (0x13 << 6) | 0x1B
    chip.host_push(payload)
    half = 44_450
    carrier_edges = []
    previous = 0
    for clock in range(29 * half):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not previous:
            carrier_edges.append(clock)
        previous = level

    # The first start bit starts with a space. Discard the first and last
    # 2 us of each half-bit when checking presence near carrier boundaries.
    start = carrier_edges[0] - half
    bits = [1, 1] + [(payload >> bit) & 1 for bit in range(11, -1, -1)]
    for index, mark in enumerate(level for bit in bits for level in (1 - bit, bit)):
        left = start + index * half + 100
        right = start + (index + 1) * half - 100
        edges = [edge for edge in carrier_edges if left <= edge < right]
        if mark:
            assert 30 <= len(edges) <= 33
            assert all(b - a in (1388, 1389) for a, b in zip(edges, edges[1:]))
        else:
            assert not edges
