"""Frozen #12 mixed traffic fixture, not a production firmware personality.

Both EEPROM lanes and U0 are unchanged. U1 samples a raw 10-bit 8N1 word
directly into the existing blocking HOST_OUT. Model register service and
native host SPI service are intentionally distinct premises.
"""
from dataclasses import dataclass

import tripc
from kernels import PROGRAMS
from protomodels import uart
from protomodels.i2c_memory import MemoryController
from tripsim.isa import TAG_DATA

CORE_HZ = 50_000_000
UART_BIT_CLOCKS = 50
UART_SPACING = 1400
UART_BYTES = (0x53, 0xAC, 0x00, 0xFF)
UART_RECOVERY = 0xA6
MODEL_DRAIN_CLOCKS = 224
MODEL_OVERLOAD_DRAIN_AFTER = 5400
RECOVERY_CLOCK = 6500


@dataclass(frozen=True)
class MixedCase:
    case_id: str
    period: int
    high: int
    offset: int


# Freeze the finite grid before execution; no boundary maximum is implied.
CASES = (
    MixedCase("fmplus-offset0", 50, 13, 0),
    MixedCase("fmplus-offset1", 50, 13, 1),
    MixedCase("fmplus-offset17", 50, 13, 17),
    MixedCase("fast-offset17", 125, 60, 17),
)


def image():
    source = (PROGRAMS / "i2c_target_eeprom.trw").read_text(encoding="utf-8")
    source = source.replace("program i2c_target_eeprom", "program envelope_mixed", 1)
    anchor = "own uio0 U0"
    assert source.count(anchor) == 1
    source = source.replace(anchor, anchor + "\npin U1: pin_a=ui0 rxmode=shift_rx nbits=10 period=50 idle=1\n"
                            "connect HOST_OUT <- U1.rx", 1)
    return tripc.compile_text(source)[0]


class ObservedController(MemoryController):
    """Record resolved bus START/STOP independently of scripted controller log."""
    def __init__(self, *args):
        super().__init__(*args)
        self.previous_bus = (1, 1)
        self.bus_edges = []

    def step(self, scl, sda):
        prev_scl, prev_sda = self.previous_bus
        if prev_scl and scl and prev_sda != sda:
            self.bus_edges.append("STOP" if sda else "START")
        self.previous_bus = scl, sda
        return super().step(scl, sda)


def controller(case):
    ctrl = ObservedController(case.period, case.high)
    ctrl.write(0x50, bytes((0x20, 0xA5, 0x3C)))
    ctrl.random_read(0x50, 0x20, 2)
    ctrl.read(0x51, 1)  # wrong address: explicit NACK
    ctrl.random_read(0x50, 0x21, 1)  # known-good recovery without reloading
    return ctrl


EXPECTED_I2C_LOG = [
    ("START",), ("W", 0xA0, True), ("W", 0x20, True), ("W", 0xA5, True),
    ("W", 0x3C, True), ("STOP",),
    ("START",), ("W", 0xA0, True), ("W", 0x20, True), ("START",),
    ("W", 0xA1, True), ("R", 0xA5, True), ("R", 0x3C, False), ("STOP",),
    ("START",), ("W", 0xA3, False), ("STOP",),
    ("START",), ("W", 0xA0, True), ("W", 0x21, True), ("START",),
    ("W", 0xA1, True), ("R", 0x3C, False), ("STOP",),
]


def check_i2c(ctrl):
    assert ctrl.done(), "I2C peer did not finish"
    assert ctrl.log == EXPECTED_I2C_LOG, ctrl.log
    assert ctrl.bus_edges == [r[0] for r in EXPECTED_I2C_LOG if r[0] in ("START", "STOP")]
    assert [(r["byte"], r["acked"]) for r in ctrl.ack_records] == [
        (r[1], r[2]) for r in EXPECTED_I2C_LOG if r[0] == "W"]
    for r in ctrl.ack_records:
        assert r.get("controller_released_on_rise") is True, r
        assert not r.get("extra_rise") and not r.get("controller_drove_high_phase"), r
        assert not r.get("changed_while_high"), r
        assert r.get("sda_on_rise") == (0 if r["acked"] else 1), r
        if r["acked"]:
            assert r.get("setup_clocks", 0) >= ctrl.required_setup, r
    return min(r["setup_clocks"] for r in ctrl.ack_records if r["acked"])


def uart_schedule(case, recovery=False):
    starts = [100 + case.offset + i * UART_SPACING for i in range(len(UART_BYTES))]
    data = list(UART_BYTES)
    if recovery:
        starts.append(RECOVERY_CLOCK)
        data.append(UART_RECOVERY)
    frames = [uart.encode((b,), UART_BIT_CLOCKS, idle_bits=0) for b in data]
    assert all(len(f) == 10 * UART_BIT_CLOCKS for f in frames)
    wave = [1] * (starts[-1] + 10 * UART_BIT_CLOCKS + 10)
    for offset, frame in zip(starts, frames):
        wave[offset:offset + len(frame)] = frame
    assert uart.decode(wave, UART_BIT_CLOCKS) == [(b, True) for b in data]
    return starts, data, wave


def raw_word(byte):
    return (TAG_DATA, 0x200 | byte << 1)


def check_uart(accepted, delivered, offered, rejected, expected, *, exact_offer=True):
    """Independent ordered token ledger; does not equate model with native service."""
    assert offered == len(accepted) + rejected, (offered, accepted, rejected)
    assert [tuple(t) for _, t in accepted] == [raw_word(b) for b in expected], accepted
    assert [tuple(t) for _, t in delivered] == [raw_word(b) for b in expected], delivered
    assert all(a[0] <= b[0] for a, b in zip(accepted, delivered)), (accepted, delivered)
    assert all(a[0] < b[0] for a, b in zip(accepted, accepted[1:]))
    assert all(a[0] < b[0] for a, b in zip(delivered, delivered[1:]))
    if exact_offer:
        assert rejected == 0
    return [d[0] - a[0] for a, d in zip(accepted, delivered)]
