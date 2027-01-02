"""Offline unit tests for Host.load() known chip-fault preflight warnings."""
from __future__ import annotations

import warnings

import pytest

from host.host import HM, Host
from tripc import compile_text
from tripc.fault_warnings import SOUNDINESS_LIMITS

BAD_173_TRW = """\
program host_bad173
pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=100 sampleofs=0.5 sjw=10 idle=1 idle_bits=2 order=msb nbits=8
connect U0.tx <- L0.O0
lane L0:
    slot: when I0 is EVENT do CALL send_jam <- I0, deq
routine send_jam:
    load16 r1, 0xB001
    out O0, r1, CTRL
    ret
"""

CLEAN_TRW = """\
program host_clean
pin U0: pin_a=uo0 txmode=level period=100 idle=1
connect U0.tx <- L0.O0
table DECOYS:
    0xB401, 0x6028, 0x8000
lane L0:
    slot: when I0 is DATA do MOV O0 <- I0, deq
"""


class FakeHostXfer:
    """In-memory SPI stub (zero loopback HTTP, zero POSIX deps)."""

    def __init__(self, started: bool = False):
        self.started = started
        self.writes = 0

    def __call__(self, payload: bytes) -> bytes:
        cmd = payload[0]
        if cmd & 0x80:
            self.writes += 1
            return bytes(len(payload))
        # Read reply: 4 header bytes + n*2 data bytes
        addr = (payload[1] << 8) | payload[2]
        out = bytearray(len(payload))
        if addr == HM["run"] and self.started:
            out[4] = 0x80
        return bytes(out)


def test_host_load_defaults_to_v12_and_is_silent():
    img, _ = compile_text(BAD_173_TRW)
    xfer = FakeHostXfer()
    h = Host(xfer)
    with warnings.catch_warnings(record=True) as rec:
        warnings.simplefilter("always")
        h.load(img)
    assert rec == []
    assert xfer.writes > 0


def test_host_load_warns_on_fault_173_for_v110_and_still_loads():
    img, _ = compile_text(BAD_173_TRW)
    xfer = FakeHostXfer()
    h = Host(xfer)
    with pytest.warns(RuntimeWarning, match=r"fault #173") as rec:
        h.load(img, chip_version="v1.1.0")
    assert SOUNDINESS_LIMITS in str(rec[0].message)
    assert xfer.writes > 0


def test_host_load_error_on_fault_aborts_before_writes():
    img, _ = compile_text(BAD_173_TRW)
    xfer = FakeHostXfer()
    h = Host(xfer)
    with pytest.raises(RuntimeError, match=r"fault #173"):
        h.load(img, chip_version="v1.1.0", error_on_fault=True)
    assert xfer.writes == 0


def test_host_load_respects_warn_opt_out_and_disabled_ids():
    img, _ = compile_text(BAD_173_TRW)
    h1 = Host(FakeHostXfer())
    with warnings.catch_warnings(record=True) as rec:
        warnings.simplefilter("always")
        h1.load(img, chip_version="v1.1.0", warn_faults=False)
    assert rec == []

    h2 = Host(FakeHostXfer())
    with warnings.catch_warnings(record=True) as rec2:
        warnings.simplefilter("always")
        h2.load(img, chip_version="v1.1.0", disabled_faults=("173",))
    assert rec2 == []


def test_host_load_clean_and_decoy_silent():
    img, _ = compile_text(CLEAN_TRW)
    xfer = FakeHostXfer()
    h = Host(xfer)
    with warnings.catch_warnings(record=True) as rec:
        warnings.simplefilter("always")
        h.load(img, chip_version="v1.1.0")
    assert rec == []
    assert xfer.writes > 0
