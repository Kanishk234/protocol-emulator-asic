"""The byte labels of waves.py, on hand-made waveforms."""

import gzip

from host import waves


def recording(tmp_path, runs):
    path = tmp_path / "a.rpl.gz"
    path.write_bytes(gzip.compress(b"".join((word | clocks << 43).to_bytes(8, "little") for word, clocks in runs)))
    return waves.Recording(path)


def test_edges_follow_the_hold_counts(tmp_path):
    r = recording(tmp_path, [(1 << 16, 5), (1 << 16, 2), (0, 3), (1 << 16 | 1 << 9, 4)])
    assert r.clocks == 14
    assert r.edges("uo0") == [(0, 1), (7, 0), (10, 1)]
    assert r.edges("uio_in1") == [(0, 0), (10, 1)]


def changes(levels, step):
    out = []
    for i, level in enumerate(levels):
        if not out or out[-1][1] != level:
            out.append((i * step, level))
    return out


def test_uart():
    frame = lambda byte: [0] + [byte >> i & 1 for i in range(8)] + [1]
    line = changes([1, 1] + frame(0xA5) + frame(0x00) + [1], 50)
    assert [value for _, _, value in waves.uart_bytes(line, 1_000_000)] == [0xA5, 0x00]


def test_spi_ignores_clocks_while_deselected():
    bits = [0xC3 >> i & 1 for i in range(7, -1, -1)]
    data = changes([1] * 8 + [b for bit in bits for b in (bit, bit)], 4)
    sck = changes([0, 1] * 4 + [0, 1] * 8 + [0], 4)
    assert [value for _, _, value in waves.spi_bytes(sck, data, [(0, 1), (30, 0)])] == [0xC3]


def test_i2c_start_stop_and_ack():
    sda, scl = [1, 0], [1, 1]
    for bit in [0xA2 >> i & 1 for i in range(7, -1, -1)] + [1]:
        sda += [bit] * 3
        scl += [0, 1, 0]
    # sda moves together with scl falling, as on a bus with no hold time in the samples
    sda, scl = changes(sda + [0, 0, 1], 10), changes(scl + [0, 1, 1], 10)
    sda = [(clock + (1 if clock and clock != 10 else 0), level) for clock, level in sda]
    assert [value for _, _, value in waves.i2c_bytes(sda, scl)] == [0xA2]
