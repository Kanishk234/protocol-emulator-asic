"""Check timing and bit patterns at the simulated pads."""

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_DATA


def test_pwm_capture_across_timestamp_wrap():
    chip = Chip(lanes=1)
    load_program(chip, "pwm_capture")
    chip.cycle = (32768 - 9) * 50
    chip.settle_inputs(ui=0)
    for level, ticks in [(1, 12), (0, 18), (1, 5), (0, 27), (1, 8)]:
        chip.ui_in = level
        chip.run_for(ticks * 50)
    assert list(chip.host_out) == [
        (TAG_DATA, 12), (TAG_DATA, 30), (TAG_DATA, 5), (TAG_DATA, 32)
    ]


def test_step_dir_count_and_direction_setup():
    chip = Chip(lanes=1)
    load_program(chip, "step_dir_tx")
    for word in (0x8000, 3, 0x8002):
        chip.host_push(word)
    previous_step = previous_dir = 0
    step_edges = []
    dir_edges = []
    for clock in range(6500):
        chip.step()
        pins = chip.outputs()[0]
        step, direction = pins & 1, (pins >> 1) & 1
        if step and not previous_step:
            step_edges.append((clock, direction))
        if direction != previous_dir:
            assert not step
            dir_edges.append(clock)
        previous_step, previous_dir = step, direction
    assert [direction for _, direction in step_edges] == [0, 0, 0, 1, 1]
    assert len(dir_edges) == 1 and step_edges[3][0] - dir_edges[0] >= 256
    assert step_edges[3][0] - step_edges[2][0] >= 1000
    assert [step_edges[i + 1][0] - step_edges[i][0] for i in (0, 1, 3)] == [1000] * 3


def test_morse_dot_dash_letter_and_word_spacing():
    chip = Chip(lanes=1)
    load_program(chip, "morse_key_tx", DOT_TICKS=40)
    for character in b"SOS 5":
        chip.host_push(character)
    rising, falling = [], []
    previous = 0
    for clock in range(500_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level != previous:
            (rising if level else falling).append(clock)
        previous = level

    dot = 10_000
    assert [(b - a) // dot for a, b in zip(rising, falling)] == [1, 1, 1, 3, 3, 3, 1, 1, 1, 1, 1, 1, 1, 1]
    assert [b - a for a, b in zip(falling, rising[1:])] == [
        dot * spacing for spacing in (1, 1, 3, 1, 1, 3, 1, 1, 7, 1, 1, 1, 1)
    ]


def test_samsung32_address_redundancy_command_and_carrier():
    chip = Chip(lanes=1)
    load_program(chip, "ir_samsung32_tx")
    address, command = 0x31, 0xC2
    chip.host_push((command << 8) | address)
    starts, marks = [], []
    preceding, previous_level = -10_000, 0
    for clock in range(3_200_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not previous_level:
            if clock - preceding > 1600:
                starts.append(clock)
                marks.append([])
            marks[-1].append(clock)
            preceding = clock
        previous_level = level
    assert len(starts) == 34
    assert all(b - a in (1315, 1316) for mark in marks for a, b in zip(mark, mark[1:]))
    assert all(20 <= len(mark) <= 22 for mark in marks[1:])
    bits = [(byte >> index) & 1 for byte in (address, address, command, command ^ 0xFF) for index in range(8)]
    intervals = [9000 * 50] + [560 * 50 * (4 if bit else 2) for bit in bits]
    assert all(abs(b - a - interval) <= 1 for a, b, interval in zip(starts, starts[1:], intervals))


def test_ppm_receive_widths_invalid_frame_and_recovery():
    from tripsim.isa import TAG_ERR, TAG_EVENT

    chip = Chip(lanes=1)
    load_program(chip, "rc_ppm4_rx")
    chip.settle_inputs(ui=0)

    frames = [(1000, 1100, 1300, 1500), (1100, 700), (1900, 2000, 1000, 1250)]
    for gap in [3500, *frames[0], 3500, *frames[1], 3500, *frames[2], 3500]:
        chip.ui_in = 1
        chip.run_for(50 * 300)
        chip.ui_in = 0
        chip.run_for(50 * (gap - 300))
    chip.ui_in = 1
    chip.run_for(250)

    assert list(chip.host_out) == [
        *((TAG_DATA, width) for width in frames[0]), (TAG_EVENT, 4),
        (TAG_DATA, 1100), (TAG_ERR, 700),
        *((TAG_DATA, width) for width in frames[2]), (TAG_EVENT, 4),
    ]


def test_sk6812_rgbw_buffers_both_words_and_resets():
    chip = Chip(lanes=1)
    load_program(chip, "sk6812_rgbw_pixel")
    chip.host_push(0xC53A)
    for _ in range(6000):
        chip.step()
        assert chip.outputs()[0] & 1 == 0, "pixel emitted before the white/blue word arrived"

    chip.host_push(0x1881)
    chip.host_push(0x01F2)
    chip.host_push(0x0304)
    rising, falling = [], []
    previous = 0
    for clock in range(12_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level != previous:
            (rising if level else falling).append(clock)
        previous = level

    expected = [30 if value >> bit & 1 else 15
                for value in (0xC53A1881, 0x01F20304) for bit in range(31, -1, -1)]
    assert [b - a for a, b in zip(rising, falling)] == expected
    for start in (0, 32):
        times = rising[start:start + 32]
        assert [b - a for a, b in zip(times, times[1:])] == [60] * 31
    assert rising[32] - falling[31] >= 5000
