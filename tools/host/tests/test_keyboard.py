import pytest

from host.keyboard import key, type_text


def test_known_codes():
    # HID Usage Tables, keyboard page 0x07
    assert [key(c) for c in "az19 0\n"] == [0x04, 0x1D, 0x1E, 0x26, 0x2C, 0x27, 0x28]
    assert [key(c) for c in "A!)?"] == [0x204, 0x21E, 0x227, 0x238]


def test_every_printable_character_has_its_own_key():
    printable = [chr(c) for c in range(32, 127)]
    assert len({key(c) for c in printable}) == 95


def test_release_after_each_key():
    assert type_text("ll") == [0x0F, 0, 0x0F, 0]
    with pytest.raises(ValueError):
        type_text("é")
