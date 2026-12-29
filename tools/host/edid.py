"""The monitor description (EDID 1.3, 128 bytes) in programs/edid_monitor.trw.

Written from the VESA E-EDID layout. `python tools/host/edid.py` prints the table for the firmware,
and `python tools/host/edid.py volume` those of programs/volume_monitor.trw.
"720p" is only a mode that a PC can choose: nothing receives a picture.
"""

import sys

HEADER = [0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00]
SRGB = [0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54]
MODE_720P = [0x01, 0x1D, 0x00, 0x72, 0x51, 0xD0, 0x1E, 0x20, 0x6E, 0x28, 0x55, 0x00, 0, 0, 0, 0, 0, 0x1E]


def maker(letters):
    """Three letters, 5 bits each. "TRW" is made up here, not a registered maker code."""
    a, b, c = (ord(x) - 64 for x in letters)
    word = a << 10 | b << 5 | c
    return [word >> 8, word & 0xFF]


def text(kind, value):
    assert len(value) <= 13
    return [0, 0, 0, kind, 0] + list((value + "\n" if len(value) < 13 else value).ljust(13).encode())


def edid(name="TRIPWIRE", note="FROM FIRMWARE"):
    data = (HEADER + maker("TRW") + [0x01, 0x00] + [1, 0, 0, 0] + [52, 2026 - 1990] + [1, 3]
            + [0x80, 0, 0, 0x78, 0x0A]                         # digital, size unknown, gamma 2.2, RGB
            + SRGB + [0x20, 0, 0] + [1, 1] * 8                  # 640 x 480 at 60 Hz as the fallback
            + MODE_720P + text(0xFC, name) + text(0xFE, note)
            + [0, 0, 0, 0xFD, 0, 59, 61, 31, 46, 8, 0, 0x0A] + [0x20] * 6
            + [0])                                              # no extension block
    return data + [-sum(data) & 0xFF]


def volume_name(number):
    return f"VOLUME {number:02}"


def volume_tables(start=13):
    """MEMORY with the name VOLUME 13, and for each volume from 0 to 31 its two digits and the checksum."""
    all_of_them = [edid(volume_name(number), "TRIPWIRE") for number in range(32)]
    return dict(MEMORY=all_of_them[start], TENS=[data[84] for data in all_of_them],
                ONES=[data[85] for data in all_of_them], CHECK=[data[127] for data in all_of_them])


def rows(data):
    return "\n".join("    " + ", ".join(f"0x{byte:02X}" for byte in data[i:i + 8]) for i in range(0, len(data), 8))


if __name__ == "__main__":
    if sys.argv[1:] == ["volume"]:
        print("\n".join(f"table {name}:\n{rows(data)}" for name, data in volume_tables().items()))
    else:
        print(rows(edid()))
