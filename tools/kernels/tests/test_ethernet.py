"""The tables of the 10BASE-T demos match the reference generator."""

from kernels import compile_kernel
from protomodels import ethernet

BODY = b"\xff" * 6 + bytes([2, 0, 0, 0, 0, 1]) + b"\x88\xb5" + b"TRIPWIRE 10BASE-T TX" + bytes(26)


def test_transmit_tables():
    sram = compile_kernel("eth10_tx")["sram"]
    table = [ethernet.word(b) for b in range(256)]
    data = ethernet.frame(BODY)
    packed = [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]
    joined = table + packed
    assert any(sram[i:i + len(joined)] == joined for i in range(len(sram)))


def test_reference_round_trip_and_bad_fcs():
    data = ethernet.frame(BODY)
    received = ethernet.body(ethernet.bits(ethernet.cells(data) + [1] * 6))
    assert received == data[8:] and ethernet.fcs_ok(received)
    damaged = bytes([received[0] ^ 1]) + received[1:]
    assert not ethernet.fcs_ok(damaged)
