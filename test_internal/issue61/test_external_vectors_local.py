"""Local Issue #61 verification: pinned decoder hashes, glue tests, and tripsim replays.

Runs on Windows and Linux without sigrok-cli or Verilator. When `dynamixel-sdk`
and `pyprofibus` are installed (or `ISSUE61_REQUIRE_EXTERNAL_SDKS=1` in CI),
also validates the official ROBOTIS e-Manual Protocol 2.0 packets and
pyprofibus FDL telegrams directly through the upstream libraries.
"""

import importlib.util
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "test_internal" / "issue61"))

import sigrok_support  # noqa: E402
import tripc  # noqa: E402
import tripwire_spec as S  # noqa: E402
from external_judges import (  # noqa: E402
    build_dynamixel2_tx,
    judge_dynamixel2_rx,
    judge_profibus_sd1,
    parse_cjtag_idcodes,
    parse_uart_stage1,
)
from tripsim import Chip  # noqa: E402

REQUIRE_SDKS = os.environ.get("ISSUE61_REQUIRE_EXTERNAL_SDKS") == "1"
HAS_DXL = importlib.util.find_spec("dynamixel_sdk") is not None
HAS_PROFIBUS = importlib.util.find_spec("pyprofibus") is not None

DATA = S.TAGS["DATA"]
EVENT = S.TAGS["EVENT"]
ERR = S.TAGS["ERR"]

# Official ROBOTIS e-Manual Protocol 2.0 example packets (emanual.robotis.com/docs/en/dxl/protocol_2_0/):
DXL_PING_ID1 = bytes.fromhex("FF FF FD 00 01 03 00 01 19 4E")
DXL_STATUS_ID1_XM430 = bytes.fromhex("FF FF FD 00 01 07 00 55 00 06 04 26 65 5D")
DXL_PING_BROADCAST = bytes.fromhex("FF FF FD 00 FE 03 00 01 31 42")
DXL_READ_POS_ID1 = bytes.fromhex("FF FF FD 00 01 07 00 02 84 00 04 00 1D 15")

# 25-byte SBUS frame (0x0F header, 16x11-bit LSB-first channels, flags 0x00, 0x00 footer):
SBUS_VEC = bytes.fromhex(
    "0F 01 04 20 00 FF 07 40 00 02 10 80 2C 64 21 0B 59 08 40 00 02 10 80 00 00"
)
SBUS_VEC_CHANNELS = [
    1025, 1024, 1024, 1023,
    1024, 1024, 1024, 1024,
    1068, 1068, 1068, 1068,
    1024, 1024, 1024, 1024,
]


def _host_pop_all(chip):
    out = []
    while chip.host_out:
        out.append(chip.host_out.popleft())
    return out


def _drive_ui0_bits(chip, levels, clocks_per_bit, start_pad=0):
    if start_pad:
        chip.run_for(start_pad)
    for lvl in levels:
        chip.ui_in = (chip.ui_in & ~1) | (lvl & 1)
        chip.run_for(clocks_per_bit)


def _drive_uio0_bytes(chip, data, clocks_per_bit):
    for b in data:
        for lvl in [0] + [(b >> i) & 1 for i in range(8)] + [1]:
            chip.uio_in = (chip.uio_in & ~1) | lvl
            chip.run_for(clocks_per_bit)
    chip.uio_in |= 1


def _sample_uart_wire(chip, read_bit_fn, n_bytes, clocks_per_bit, parity=None, max_clocks=20000):
    """Sample async serial bytes from a simulated chip pad (LSB first)."""
    out = []
    deadline = chip.cycle + max_clocks
    for _ in range(n_bytes):
        while read_bit_fn(chip) != 0:
            if chip.cycle >= deadline:
                raise AssertionError(f"Timed out waiting for start bit of byte {len(out)}")
            chip.step()
        chip.run_for(clocks_per_bit + clocks_per_bit // 2)
        val = 0
        for i in range(8):
            val |= (read_bit_fn(chip) & 1) << i
            chip.run_for(clocks_per_bit)
        if parity == "even":
            p = read_bit_fn(chip) & 1
            assert (bin(val).count("1") + p) % 2 == 0, f"Even parity mismatch on 0x{val:02X}"
            chip.run_for(clocks_per_bit)
        assert read_bit_fn(chip) == 1, f"Stop bit missing on byte {len(out)} (0x{val:02X})"
        chip.run_for(clocks_per_bit // 2)
        out.append(val)
    return bytes(out)


def _sbus_wire_bits(byte):
    bits = [(byte >> i) & 1 for i in range(8)]
    normal = [0] + bits + [sum(bits) % 2, 1, 1]
    return [1 - b for b in normal]


def _profibus_wire_bits(byte):
    bits = [(byte >> i) & 1 for i in range(8)]
    return [0] + bits + [sum(bits) % 2, 1]


def test_vendor_issue61_provenance_and_env():
    prov = sigrok_support.verify_vendor(sigrok_support.ISSUE61_VENDOR)
    assert prov["revision"] == "71f451443029322d57376214c330b518efd84f88"
    for name in (
        "sbus_futaba/__init__.py",
        "sbus_futaba/pd.py",
        "cjtag/__init__.py",
        "cjtag/pd.py",
        "common/__init__.py",
        "common/srdhelper/__init__.py",
        "common/srdhelper/mod.py",
        "COPYING",
    ):
        assert name in prov["files"]
    env_sbus = sigrok_support.decoder_environment("uart:rx=DATA,sbus_futaba")
    assert env_sbus["SIGROKDECODE_DIR"] == str(sigrok_support.ISSUE61_VENDOR)
    env_cjtag = sigrok_support.decoder_environment("cjtag:tckc=TCKC:tmsc=TMSC")
    assert env_cjtag["SIGROKDECODE_DIR"] == str(sigrok_support.ISSUE61_VENDOR)
    env_uart = sigrok_support.decoder_environment("uart:rx=WIRE")
    assert env_uart.get("SIGROKDECODE_DIR") != str(sigrok_support.ISSUE61_VENDOR)


def test_vendor_tamper_detection(tmp_path):
    (tmp_path / "a.py").write_bytes(b"original")
    (tmp_path / "PROVENANCE.json").write_text(
        '{"files": {"a.py": {"sha256": "' + ("0" * 64) + '"}}}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="changed"):
        sigrok_support.verify_vendor(tmp_path)


def test_uart_stage1_parser_and_mutants():
    # Payload containing 0xFE (Dynamixel broadcast ID) must NOT be mistaken for Frame error.
    good = "uart-1: FF\nuart-1: FF\nuart-1: FD\nuart-1: 00\nuart-1: FE\n"
    assert parse_uart_stage1(good, "") == bytes.fromhex("FF FF FD 00 FE")
    for warn in (
        "uart-1: Frame error\n",
        "uart-1: Parity error\n",
        "uart-1: FE\n",
        "uart-1: Break condition\n",
    ):
        with pytest.raises(AssertionError, match="UART warnings"):
            parse_uart_stage1("uart-1: 10\n", warn)


def test_cjtag_parser():
    txt = (
        "cjtag-1: OSCAN1\n"
        "cjtag-1: DR TDO: 01001011101000000000010001110111 (0x4ba00477), 32 bits\n"
    )
    seen, tdo = parse_cjtag_idcodes(txt)
    assert seen is True
    assert tdo == [("01001011101000000000010001110111", 0x4BA00477, 32)]
    seen2, tdo2 = parse_cjtag_idcodes("cjtag-1: FOUR_WIRE\n")
    assert seen2 is False and tdo2 == []


@pytest.mark.skipif(not HAS_DXL and not REQUIRE_SDKS, reason="dynamixel-sdk not installed locally")
def test_official_dynamixel_sdk_vectors_and_mutants():
    assert build_dynamixel2_tx(1, 0x01) == DXL_PING_ID1
    assert build_dynamixel2_tx(0xFE, 0x01) == DXL_PING_BROADCAST
    assert build_dynamixel2_tx(1, 0x02, [0x84, 0x00, 0x04, 0x00]) == DXL_READ_POS_ID1

    pkt, res, err = judge_dynamixel2_rx(DXL_STATUS_ID1_XM430)
    assert res == 0 and err == 0
    assert bytes(pkt) == DXL_STATUS_ID1_XM430

    # Negative controls: 1-bit CRC flip, flipped payload byte, truncated packet
    for idx in (len(DXL_STATUS_ID1_XM430) - 1, 9):
        bad = bytearray(DXL_STATUS_ID1_XM430)
        bad[idx] ^= 0x01
        _, bad_res, _ = judge_dynamixel2_rx(bytes(bad))
        assert bad_res != 0, f"SDK failed to reject mutated byte {idx}"
    _, trunc_res, _ = judge_dynamixel2_rx(DXL_STATUS_ID1_XM430[:-3])
    assert trunc_res != 0


def test_dynamixel2_tripsim_official_emanual_replay():
    img, _ = tripc.compile_file(ROOT / "programs" / "dynamixel2_ping.trw")
    chip = Chip(lanes=2)
    chip.uio_in = 0xFF
    tripc.load(chip, img)
    chip.run()
    chip.run_for(50)

    # Push servo ID=1 and capture exact transmitted Ping bytes (1 Mbaud @ 50 MHz = 50 clk/bit)
    chip.fabric.producers["HOST_IN"].load(DATA, 1)

    def read_uio0(c):
        _, uio_out, uio_oe = c.outputs()
        return (uio_out & 1) if (uio_oe & 1) else (c.uio_in & 1)

    tx = _sample_uart_wire(chip, read_uio0, 10, 50)
    assert tx == DXL_PING_ID1

    # Reply with official ROBOTIS e-Manual Status packet (XM430-W210)
    chip.run_for(500)
    _drive_uio0_bytes(chip, DXL_STATUS_ID1_XM430, 50)
    chip.run_for(2000)
    assert _host_pop_all(chip) == [(DATA, 1), (DATA, 0), (DATA, 0x0406), (DATA, 0x26)]

    # Negative controls: 1-bit CRC flip & corrupted instruction byte must emit ERR 1
    for idx in (13, 7):
        bad = bytearray(DXL_STATUS_ID1_XM430)
        bad[idx] ^= 0x01
        chip.fabric.producers["HOST_IN"].load(DATA, 1)
        _sample_uart_wire(chip, read_uio0, 10, 50)
        chip.run_for(500)
        _drive_uio0_bytes(chip, bytes(bad), 50)
        chip.run_for(2000)
        assert _host_pop_all(chip) == [(ERR, 1)]


@pytest.mark.skipif(not HAS_PROFIBUS and not REQUIRE_SDKS, reason="pyprofibus not installed locally")
def test_pyprofibus_fdl_and_mutants():
    from pyprofibus.fdl import FdlError, FdlTelegram_FdlStat_Con, FdlTelegram_FdlStat_Req

    req = bytes(FdlTelegram_FdlStat_Req(da=5, sa=2).getRawData())
    assert req == bytes.fromhex("10 05 02 49 50 16")
    parsed_req = judge_profibus_sd1(req)
    assert (parsed_req.da, parsed_req.sa, parsed_req.fc) == (5, 2, 0x49)

    con = bytes(FdlTelegram_FdlStat_Con(da=2, sa=5).getRawData())
    assert con == bytes.fromhex("10 02 05 00 07 16")
    parsed_con = judge_profibus_sd1(con)
    assert (parsed_con.da, parsed_con.sa, parsed_con.fc) == (2, 5, 0x00)

    # Negative controls: flipped FCS, wrong ED, wrong SD1
    for idx in (4, 5, 0):
        bad = bytearray(con)
        bad[idx] ^= 0x01
        with pytest.raises((FdlError, IndexError, ValueError)):
            judge_profibus_sd1(bytes(bad))


def test_profibus_tripsim_sd1_replay():
    img, _ = tripc.compile_file(ROOT / "programs" / "profibus_status.trw")
    chip = Chip(lanes=2)
    chip.ui_in = 1
    tripc.load(chip, img)
    chip.run()
    chip.run_for(2000)

    req = bytes.fromhex("10 05 02 49 50 16")
    want_reply = bytes.fromhex("10 02 05 00 07 16")
    bit_clks = 50_000_000 // 1_500_000  # 33 clocks (matches profibus_status.trw PERIOD)
    bits = [b for byte in req for b in _profibus_wire_bits(byte)]
    _drive_ui0_bits(chip, bits, bit_clks)

    def read_uo0(c):
        uo_out, _, _ = c.outputs()
        return uo_out & 1

    reply = _sample_uart_wire(chip, read_uo0, 6, bit_clks, parity="even", max_clocks=6000)
    assert reply == want_reply
    chip.run_for(1000)
    assert _host_pop_all(chip) == [(DATA, 2)]

    # Negative control: bad FCS must stay silent
    bad = bytes.fromhex("10 05 02 49 51 16")
    bad_bits = [b for byte in bad for b in _profibus_wire_bits(byte)]
    chip.run_for(2000)
    _drive_ui0_bits(chip, bad_bits, bit_clks)
    chip.run_for(4000)
    assert _host_pop_all(chip) == []


def test_sbus_tripsim_replay_and_mutants():
    img, _ = tripc.compile_file(ROOT / "programs" / "sbus_rx.trw")
    chip = Chip(lanes=2)
    chip.ui_in = 0
    tripc.load(chip, img)
    chip.run()
    chip.run_for(20000)

    bit_clks = 500  # 100 kbaud @ 50 MHz
    bits = [b for byte in SBUS_VEC for b in _sbus_wire_bits(byte)]
    _drive_ui0_bits(chip, bits, bit_clks)
    # Drain continuously: host_out FIFO depth is 16 and one SBUS frame emits 17 tokens.
    got = []
    for _ in range(10000):
        chip.step()
        got.extend(_host_pop_all(chip))
        if len(got) == 17:
            break
    assert got == [(DATA, c) for c in SBUS_VEC_CHANNELS] + [(EVENT, 0x00)]

    # Negative control: flipped footer byte must be dropped
    bad_footer = SBUS_VEC[:-1] + b"\x01"
    chip.run_for(25000)
    _drive_ui0_bits(chip, [b for byte in bad_footer for b in _sbus_wire_bits(byte)], bit_clks)
    chip.run_for(5000)
    assert _host_pop_all(chip) == []
