"""Model word-map tests, independent literal v1 alias and footer encodings."""
from tripsim import Chip


def test_compound_window_keeps_original_sram_mapping():
    chip = Chip()
    for i in (0, 1, 2, 3, 4, 158, 159, 160, 161, 162, 163, 164, 508, 509, 510, 511):
        value = 0x1234 + i
        assert chip.host_write(0x8000 + i, value)
        assert chip.host_read(0x9000 + i) == (0xb000 if i % 4 == 3 else value)
        assert not chip.host_write(0x9000 + i, 0xffff)
        assert chip.host_read(0x8000 + i) == value
    assert chip.host_read(0x9200) == 0


def test_compound_status_is_live_and_read_only():
    chip = Chip()
    chip.pins[0].flags.update(LATE=1)
    chip.pins[3].flags.update(OVERRUN=1)
    assert chip.host_read(0x90a3) == 0xb048
    assert chip.host_read(0x0010) == 2
    assert chip.host_read(0x0013) == 1
    assert chip.host_write(0x6001, 0x1234)
    assert chip.host_read(0x90a3) == 0xa048
    assert not chip.host_write(0x90a3, 0xffff)
    assert chip.host_read(0x90a3) == 0xa048
