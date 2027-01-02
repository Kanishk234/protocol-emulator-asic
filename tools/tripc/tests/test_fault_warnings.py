"""Tests for v1.1.0 known chip-fault warnings (#160, #166, #172, #173)."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

from tripc import compile_file, compile_text
from tripc.fault_warnings import SOUNDINESS_LIMITS, check_image_faults

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
PROGRAMS_DIR = REPO_ROOT / "programs"

# ------------------------------------------------------------------ 4 minimal bad programs
BAD_160_TRW = """\
program bad160
pin U0: pin_a=uo0 rxmode=shift_rx txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send_rxlen <- I0, deq
routine send_rxlen:
    load16 r1, 0x6028
    out O0, r1, CTRL
    ret
"""

BAD_166_TRW = """\
program bad166
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8 stuff_n=5
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send_raw <- I0, deq
routine send_raw:
    out O0, r0, DATA
    ret
"""

BAD_172_TRW = """\
program bad172
pin U0: pin_a=uo0 txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL two_samples <- I0, deq
routine two_samples:
    load16 r1, 0x8000
    out O0, r1, CTRL
    out O0, r1, CTRL
    ret
"""

BAD_172_GAP0_TRW = """\
program bad172_gap0
pin U0: pin_a=uo0 txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL two_samples <- I0, deq
routine two_samples:
    load16 r1, 0x8000
    load16 r2, 0x4000
    out O0, r1, CTRL
    out O0, r2, CTRL
    out O0, r1, CTRL
    ret
"""

BAD_173_TRW = """\
program bad173
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send_jam <- I0, deq
routine send_jam:
    load16 r1, 0xB001
    out O0, r1, CTRL
    ret
"""

# ------------------------------------------------------------------ positive detection (4/4)
@pytest.mark.parametrize(
    ("src", "expected_id", "expected_certainty", "expected_unit"),
    [
        (BAD_160_TRW, "160", "conditional", "U0"),
        (BAD_166_TRW, "166", "conditional", "U0"),
        (BAD_172_TRW, "172", "conditional", "U0"),
        (BAD_172_GAP0_TRW, "172", "conditional", "U0"),
        (BAD_173_TRW, "173", "definite", "U0"),
    ],
)
def test_detects_all_targeted_bad_programs(src, expected_id, expected_certainty, expected_unit):
    # Default target is v1.2 (all 21 known v1.1.0 faults are fixed there).
    default_image, default_report = compile_text(src)
    assert check_image_faults(default_image) == []
    assert f"fault #{expected_id}" not in default_report

    image, report = compile_text(src, chip_version="v1.1.0")
    ws = check_image_faults(image, chip_version="v1.1.0")
    ids = [w.fault_id for w in ws]
    assert expected_id in ids, f"expected #{expected_id}, got {ids}"
    match = next(w for w in ws if w.fault_id == expected_id)
    assert match.certainty == expected_certainty
    assert match.unit == expected_unit
    assert match.remediation
    assert match.rtl_ref
    assert f"# {expected_id}" not in report or f"fault #{expected_id}" in report
    assert f"fault #{expected_id}" in report


def test_detects_173_via_slot_k_and_mkctl():
    src_k = """\
program bad173_k
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    K0 = 0xB401
    slot: when I0 is EVENT do MOVB O0 <- I0, K0, deq, tag CTRL
"""
    img, _ = compile_text(src_k, chip_version="v1.1.0")
    assert [w.fault_id for w in check_image_faults(img, chip_version="v1.1.0")] == ["173"]

    src_getk = """\
program bad173_getk
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    K0 = 0xB001
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    getk r1, K0
    out O0, r1, CTRL
    ret
"""
    img2, _ = compile_text(src_getk, chip_version="v1.1.0")
    assert [w.fault_id for w in check_image_faults(img2, chip_version="v1.1.0")] == ["173"]


# ------------------------------------------------------------------ zero-FP negative controls
@pytest.mark.parametrize(
    "jam_hex",
    [
        "0xB000",  # legal response JAM
        "0xB580",  # legal 6-bit dominant response JAM
        "0xB510",  # legal armed error JAM (bit [4]=1, bit [0]=0)
        "0xB011",  # legal disarm JAM (bit [4]=1, bit [0]=1)
        "0xB002",  # legal listen-only off (bit [1]=1)
        "0xB004",  # legal listen-only on (bit [2]=1)
    ],
)
def test_173_legal_jam_encodings_silent(jam_hex):
    src = f"""\
program ok_jam
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, {jam_hex}
    out O0, r1, CTRL
    ret
"""
    img, _ = compile_text(src)
    assert check_image_faults(img, chip_version="v1.1.0") == []


def test_160_ignores_non_shift_rx_and_setn_without_rx_bit():
    src = """\
program ok160
pin U0: pin_a=uo0 rxmode=linked_rx txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0x6028
    out O0, r1, CTRL
    ret
"""
    img, _ = compile_text(src)
    assert check_image_faults(img, chip_version="v1.1.0") == []

    src_tx_only = """\
program ok160_tx
pin U0: pin_a=uo0 rxmode=shift_rx txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0x6008
    out O0, r1, CTRL
    ret
"""
    img2, _ = compile_text(src_tx_only)
    assert check_image_faults(img2, chip_version="v1.1.0") == []


def test_166_silent_when_unconnected_or_delim_or_line_crc():
    unconn = """\
program ok166_unconn
pin U0: pin_a=ui0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8 stuff_n=5
"""
    assert check_image_faults(compile_text(unconn)[0]) == []

    with_delim = """\
program ok166_delim
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8 stuff_n=5 delim=flag
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send <- I0, deq
routine send:
    out O0, r0, DATA
    ret
"""
    assert check_image_faults(compile_text(with_delim)[0]) == []

    with_crc = """\
program ok166_crc
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8 stuff_n=5
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send <- I0, deq
routine send:
    out O0, r0, DATA
    load16 r1, 0xA00F
    out O0, r1, CTRL
    ret
"""
    assert check_image_faults(compile_text(with_crc)[0]) == []


def test_172_silent_with_gap_or_different_units():
    spaced = """\
program ok172_gap
pin U0: pin_a=uo0 txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0x8000
    load16 r2, 0x4001
    out O0, r1, CTRL
    out O0, r2, CTRL
    out O0, r1, CTRL
    ret
"""
    assert check_image_faults(compile_text(spaced)[0]) == []

    diff_units = """\
program ok172_units
pin U0: pin_a=uo0 txmode=level period=100 idle=1
pin U1: pin_a=uo1 txmode=level period=100 idle=1
connect U0.tx <- L0.O0
connect U1.tx <- L0.O1
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0x8000
    out O0, r1, CTRL
    out O1, r1, CTRL
    ret
"""
    assert check_image_faults(compile_text(diff_units)[0]) == []


# ------------------------------------------------------------------ 137-program zero-FP regression
def test_zero_false_alarms_across_all_shipped_programs():
    progs = sorted(PROGRAMS_DIR.glob("*.trw"))
    assert len(progs) >= 137
    false_alarms = []
    for p in progs:
        img, _ = compile_file(p)
        ws_v12 = check_image_faults(img)
        if ws_v12:
            false_alarms.append((p.name, "v1.2", [w.format() for w in ws_v12]))
        ws_v11 = check_image_faults(img, chip_version="v1.1.0")
        if ws_v11:
            false_alarms.append((p.name, "v1.1.0", [w.format() for w in ws_v11]))
    assert false_alarms == [], f"unexpected false alarms: {false_alarms}"


# ------------------------------------------------------------------ metamorphic (Statfier-style)
def test_metamorphic_decoy_table_and_rename_invariance():
    # Injecting decoy literals 0xB401, 0x6028, 0x8000 into a data table must NOT warn.
    clean_decoys = """\
program decoy_tbl
pin U0: pin_a=uo0 rxmode=shift_rx txmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
table DECOYS:
    0xB401, 0x6028, 0x8000, 0x6525, 0x6B6B
lane L0:
    slot: when I0 is DATA do MOV O0 <- I0, deq
"""
    assert check_image_faults(compile_text(clean_decoys)[0]) == []

    # Renaming routine / adding nop keeps #173 warning invariant on v1.1.0.
    renamed = BAD_173_TRW.replace("send_jam", "my_renamed_routine").replace("ret", "nop\n    ret")
    w_orig = [w.fault_id for w in check_image_faults(compile_text(BAD_173_TRW)[0], chip_version="v1.1.0")]
    w_ren = [w.fault_id for w in check_image_faults(compile_text(renamed)[0], chip_version="v1.1.0")]
    assert w_orig == w_ren == ["173"]


# ------------------------------------------------------------------ opaque image & CLI behavior
def test_opaque_image_without_provenance_returns_empty():
    assert check_image_faults({"sram": [0xB001, 0x6028, 0x8000]}) == []


def test_cli_flags_stderr_and_byte_identical_image(tmp_path: pathlib.Path):
    bad_file = tmp_path / "bad173.trw"
    bad_file.write_text(BAD_173_TRW, encoding="utf-8")
    out_warn = tmp_path / "warn.json"
    out_nowarn = tmp_path / "nowarn.json"

    env = {"PYTHONPATH": str(REPO_ROOT / "tools")}
    # Default target is v1.2: v1.1.0-only errata are silent.
    p_default = subprocess.run(
        [sys.executable, "-m", "tripc", str(bad_file), "-o", str(out_warn)],
        capture_output=True, text=True, env={**dict(__import__("os").environ), **env}, check=False,
    )
    assert p_default.returncode == 0
    assert "fault #173" not in p_default.stderr
    assert "fault #173" not in p_default.stdout

    # Explicit v1.1.0 target emits the warning.
    p_warn = subprocess.run(
        [sys.executable, "-m", "tripc", str(bad_file), "--chip-version", "v1.1.0", "-o", str(out_warn)],
        capture_output=True, text=True, env={**dict(__import__("os").environ), **env}, check=False,
    )
    assert p_warn.returncode == 0
    assert "[fault #173 | definite | v1.1.0]" in p_warn.stderr
    assert SOUNDINESS_LIMITS in p_warn.stderr

    p_sup = subprocess.run(
        [sys.executable, "-m", "tripc", str(bad_file), "--chip-version", "v1.1.0", "-o", str(out_nowarn), "--no-warn-faults"],
        capture_output=True, text=True, env={**dict(__import__("os").environ), **env}, check=False,
    )
    assert p_sup.returncode == 0
    assert "fault #173" not in p_sup.stderr
    assert "fault #173" not in p_sup.stdout
    assert "## Warnings" not in p_sup.stdout
    # Byte-identical firmware image regardless of warning flags!
    assert out_warn.read_bytes() == out_nowarn.read_bytes()

    p_one = subprocess.run(
        [sys.executable, "-m", "tripc", str(bad_file), "--chip-version", "v1.1.0", "--no-warn-fault", "173"],
        capture_output=True, text=True, env={**dict(__import__("os").environ), **env}, check=False,
    )
    assert p_one.returncode == 0
    assert "fault #173" not in p_one.stderr
    assert "fault #173" not in p_one.stdout

    p_v12 = subprocess.run(
        [sys.executable, "-m", "tripc", str(bad_file), "--chip-version", "v1.2"],
        capture_output=True, text=True, env={**dict(__import__("os").environ), **env}, check=False,
    )
    assert p_v12.returncode == 0
    assert "fault #173" not in p_v12.stderr
    assert "fault #173" not in p_v12.stdout

    p_err = subprocess.run(
        [sys.executable, "-m", "tripc", str(bad_file), "--chip-version", "v1.1.0", "--error-on-fault"],
        capture_output=True, text=True, env={**dict(__import__("os").environ), **env}, check=False,
    )
    assert p_err.returncode == 2
    assert json.loads(out_warn.read_text(encoding="utf-8"))["program"] == "bad173"


# ------------------------------------------------------------------ auditor regressions
def test_alu_immediate_uses_bs_bit_for_173():
    # FN regression: imm=1 must be read as literal 1, not regs[1].
    fn_src = """\
program bad173_alu_imm
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0xB000
    or r1, r1, 1
    out O0, r1, CTRL
    ret
"""
    assert [w.fault_id for w in check_image_faults(compile_text(fn_src)[0], chip_version="v1.1.0")] == ["173"]

    # FP regression: imm=0x12 (0xB012, legal) must NOT be misread as regs[0x12 & 3] == regs[2] == 1.
    fp_src = """\
program ok173_alu_imm
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0xB000
    load16 r2, 1
    or r1, r1, 0x12
    out O0, r1, CTRL
    ret
"""
    assert check_image_faults(compile_text(fp_src)[0], chip_version="v1.1.0") == []


def test_166_unused_line_bit5_does_not_suppress():
    src = """\
program bad166_bit5
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8 stuff_n=5
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send <- I0, deq
routine send:
    out O0, r0, DATA
    load16 r1, 0xA020
    out O0, r1, CTRL
    ret
"""
    ws = check_image_faults(compile_text(src)[0], chip_version="v1.1.0")
    assert [w.fault_id for w in ws] == ["166"]
    assert "bit [5]" not in ws[0].remediation


def test_bitsync_requires_both_txmode_and_rxmode():
    src_173_half = """\
program ok173_half_bs
pin U0: pin_a=uo0 rxmode=shift_rx txmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r1, 0xB001
    out O0, r1, CTRL
    ret
"""
    assert check_image_faults(compile_text(src_173_half)[0]) == []

    src_166_half = """\
program ok166_half_bs
pin U0: pin_a=uo0 rxmode=shift_rx txmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8 stuff_n=5
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send <- I0, deq
routine send:
    out O0, r0, DATA
    ret
"""
    assert check_image_faults(compile_text(src_166_half)[0]) == []


def test_172_data_in_level_mode_does_not_space_sample():
    level_src = """\
program bad172_level_data
pin U0: pin_a=uo0 txmode=level period=100 idle=1
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send <- I0, deq
routine send:
    load16 r1, 0x8000
    out O0, r1, CTRL
    out O0, r0, DATA
    out O0, r1, CTRL
    ret
"""
    assert [w.fault_id for w in check_image_faults(compile_text(level_src)[0], chip_version="v1.1.0")] == ["172"]

    shift_src = """\
program ok172_shift_data
pin U0: pin_a=uo0 txmode=shift period=100 idle=1 nbits=8 order=msb
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is DATA do CALL send <- I0, deq
routine send:
    load16 r1, 0x8000
    out O0, r1, CTRL
    out O0, r0, DATA
    out O0, r1, CTRL
    ret
"""
    assert check_image_faults(compile_text(shift_src)[0]) == []


def test_movb_propagates_b_when_a_is_unknown():
    src = """\
program bad173_movb
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send <- I0, deq
routine send:
    load16 r2, 0xB001
    movb r1, r0, r2
    out O0, r1, CTRL
    ret
"""
    assert [w.fault_id for w in check_image_faults(compile_text(src)[0], chip_version="v1.1.0")] == ["173"]
