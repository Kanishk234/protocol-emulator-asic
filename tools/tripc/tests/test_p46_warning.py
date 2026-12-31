"""Tests for Issue #53 whole-image P46 warning (I2C controller placed on U1)."""
from __future__ import annotations

import pathlib
import re

import pytest

from tripc import compile_file, compile_text
from tripc.p46_warning import check_p46_warnings

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
PROGRAMS_DIR = REPO_ROOT / "programs"


def _swap_u0_u1(src: str) -> str:
    out = re.sub(r"\bU0\b", "__SWAP_U__", src)
    out = re.sub(r"\bU1\b", "U0", out)
    return out.replace("__SWAP_U__", "U1")


@pytest.mark.parametrize(
    "name",
    ["i2c_controller.trw", "smbus.trw", "tm1637_display.trw", "volume_control.trw"],
)
def test_warns_when_shipped_controller_swapped_onto_u1(name: str):
    src = (PROGRAMS_DIR / name).read_text(encoding="utf-8")
    # Unswapped shipped program must stay silent.
    _, ok_report = compile_text(src)
    assert "[P46]" not in ok_report

    # Swapping U0 <-> U1 places the controller on U1 while U0 drives U1.pin_b.
    swapped = _swap_u0_u1(src)
    img, bad_report = compile_text(swapped)
    ws = check_p46_warnings(img)
    assert len(ws) == 1
    assert "[P46]" in ws[0]
    assert "U1" in ws[0]
    assert "U0" in ws[0]
    assert "pin_b" in ws[0]
    assert "[P46]" in bad_report
    assert "Move the I2C controller to U0" in bad_report


def test_zero_false_alarms_across_all_shipped_programs():
    progs = sorted(PROGRAMS_DIR.glob("*.trw"))
    assert len(progs) >= 137
    hits = []
    for p in progs:
        img, report = compile_file(p)
        ws = check_p46_warnings(img)
        if ws or "[P46]" in report:
            hits.append((p.name, ws))
    assert hits == [], f"unexpected P46 warnings: {hits}"


def _base_p46_trw(
    *,
    u1_extra: str = "ev_reset=true ev_qual=1 ev_edge=both tx_edge=fall rxmode=linked_rx txmode=shift",
    u0_line: str = "pin U0: pin_a=uio1 pin_b=uio0 od=true idle=1 txmode=clkgen period=100",
    own_line: str = "own uio1 U0",
) -> str:
    return f"""\
program p46_case
pin U1: pin_a=uio0 pin_b=uio1 od=true idle=1 order=msb rx_edge=rise rx_nbits=8 {u1_extra}
{u0_line}
own uio0 U1
{own_line}
"""


def test_positive_and_pin_n_driver():
    img, report = compile_text(_base_p46_trw())
    assert len(check_p46_warnings(img)) == 1
    assert "[P46]" in report

    # Also catches another unit driving U1.pin_b via pin_n.
    img_n, _ = compile_text(
        _base_p46_trw(
            u0_line="pin U0: pin_a=uio2 pin_n=uio1 idle=1 txmode=level period=100",
        )
    )
    assert len(check_p46_warnings(img_n)) == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"u1_extra": "ev_reset=false ev_qual=1 ev_edge=both tx_edge=fall rxmode=linked_rx txmode=shift"},
        {"u1_extra": "ev_reset=true ev_qual=1 ev_edge=both tx_edge=fall rxmode=off txmode=shift"},
        {"u1_extra": "ev_reset=true ev_qual=1 ev_edge=both tx_edge=fall rxmode=linked_rx txmode=level"},
        {"u1_extra": "ev_reset=true ev_qual=1 ev_edge=both rxmode=linked_rx txmode=shift"},
        {"u1_extra": "ev_reset=true ev_edge=both tx_edge=fall rxmode=linked_rx txmode=shift"},
        {"u1_extra": "ev_reset=true ev_qual=1 tx_edge=fall rxmode=linked_rx txmode=shift"},
        {"own_line": ""},  # external / unowned SCL pad (I2C target pattern)
        {"own_line": "own uio1 U1"},  # U1 owns its own pin_b
        {"own_line": "own uio2 U0"},  # U0 owns an unrelated pad
        {"u0_line": "pin U0: pin_a=uio2 pin_b=uio0 od=true idle=1 txmode=clkgen period=100"},  # U0 owns uio1 but maps pin_a=uio2
    ],
)
def test_single_guard_negative_controls(kwargs: dict):
    img, report = compile_text(_base_p46_trw(**kwargs))
    assert check_p46_warnings(img) == []
    assert "[P46]" not in report


def test_ev_qual_zero_also_triggers():
    img, _ = compile_text(
        _base_p46_trw(u1_extra="ev_reset=true ev_qual=0 ev_edge=rise tx_edge=rise rxmode=linked_rx txmode=shift")
    )
    assert len(check_p46_warnings(img)) == 1


def test_opaque_image_and_non_mutation():
    assert check_p46_warnings({}) == []
    assert check_p46_warnings({"pins": {}, "own": []}) == []

    # Check warning emits no mutation to compiled image dict.
    img, _ = compile_text(_base_p46_trw())
    snap = dict(img)
    ws = check_p46_warnings(img)
    assert len(ws) == 1
    assert img == snap


def test_audit_edge_cases():
    # [MEDIUM] ev_qual=true/false encodes to EV_QUAL_1/EV_QUAL_0 in pinregs.py.
    for val in ("true", "false"):
        img, _ = compile_text(
            _base_p46_trw(
                u1_extra=f"ev_reset=true ev_qual={val} ev_edge=both tx_edge=fall rxmode=linked_rx txmode=shift"
            )
        )
        assert len(check_p46_warnings(img)) == 1, f"missed ev_qual={val}"

    # [LOW] Last-write-wins own resolution: overwrite to U1 clears warning; overwrite to U2 warns on U2 only.
    img_cleared, _ = compile_text(_base_p46_trw(own_line="own uio1 U0\nown uio1 U1"))
    assert check_p46_warnings(img_cleared) == []

    img_u2, _ = compile_text(
        _base_p46_trw(
            u0_line="pin U2: pin_a=uio1 pin_b=uio0 od=true idle=1 txmode=clkgen period=100",
            own_line="own uio1 U0\nown uio1 U2",
        )
    )
    ws_u2 = check_p46_warnings(img_u2)
    assert len(ws_u2) == 1 and "U2 owns and drives" in ws_u2[0]

    # [LOW] Input-only pad (ui0) and host pad (uo3) are not drivable by owner registers.
    input_src = """\
program p46_ui0
pin U1: pin_a=uio0 pin_b=ui0 od=true idle=1 order=msb rx_edge=rise rx_nbits=8 ev_reset=true ev_qual=1 ev_edge=both tx_edge=fall rxmode=linked_rx txmode=shift
pin U0: pin_a=ui0 txmode=clkgen period=100
own ui0 U0
"""
    assert check_p46_warnings(compile_text(input_src)[0]) == []

    # [INFO] ev_pin=c still warns conservatively matching RTL.
    img_c, _ = compile_text(
        _base_p46_trw(
            u1_extra="ev_pin=c ev_reset=true ev_qual=1 ev_edge=both tx_edge=fall rxmode=linked_rx txmode=shift"
        )
    )
    assert len(check_p46_warnings(img_c)) == 1
