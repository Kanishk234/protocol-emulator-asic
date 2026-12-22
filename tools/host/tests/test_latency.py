"""P1 opt-in release probes, tested at the Host SPI exchange boundary.

Script both the replies and every allowed request. In particular, extra ACKs,
missing postchecks and reads before confirmation must all break these tests.
Addresses and status bits follow trw_defs.vh and trw_host.v, independently of
the SDK's address helpers. A reset test models re-arming with a new arm ID.
"""
from collections import deque
from dataclasses import replace

import pytest

from host import Host
from host.rolling_core import Batch, EndOfArm, StreamFault, open_uart_ring


def rd(addr, *words):
    data = b"".join(word.to_bytes(2, "big") for word in words)
    return addr.to_bytes(3, "big") + bytes(1 + len(data)), bytes(4) + data


def ack(end, lost=False):
    return b"\x80\x60\x01" + end.to_bytes(2, "big"), OSError("ACK lost") if lost else bytes(5)


def status(released, committed=133, *, irq=False, free=True, flags=0):
    result = [rd(0x80A0, committed, released, 7)]
    if irq:
        # Assert unrelated U1, HOST_OUT and DROPPED even when HOST_IN is busy.
        result.append(rd(4, 0x502 | (int(free) << 9) | bool(flags)))
    if flags or not irq:
        result.append(rd(0x10, flags))
    return result


def send(irq, *, free=True, lost=False, flags=0):
    result = status(117, irq=irq, free=free, flags=flags)
    if not irq:
        result.append(rd(0x6004, 0xC000 if free else 0x8000))
    if free:
        result.append(ack(125, lost))
    return result


class Wire:
    def __init__(self):
        self.script = deque()

    def __call__(self, request):
        assert self.script, f"unexpected transfer: {request.hex()}"
        expected, reply = self.script.popleft()
        assert request == expected
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def wire():
    bus = Wire()
    yield bus
    assert not bus.script, f"missing transfers: {bus.script}"


@pytest.fixture(params=[False, True], ids=["stock-status", "irq-status"])
def stream(wire, request):
    irq = request.param
    wire.script.extend([
        *status(117), *status(117), rd(0x8095, *range(117, 125)), *status(117),
    ])
    reader = open_uart_ring(Host(wire), arm_id=7, burst=8, irq_release=irq)
    first = reader.read()
    assert first == Batch(7, 117, tuple(range(117, 125)))
    assert not wire.script
    return reader, first, irq


WRAPPED = [rd(0x809D, 125, 126, 127), rd(0x8020, *range(128, 133))]


@pytest.mark.parametrize("fused", [False, True])
def test_busy_then_confirm_and_split_wrap(wire, stream, fused):
    reader, first, irq = stream
    release = reader.release_accepted_and_read if fused else reader.release_accepted
    for ready in (False, True):
        wire.script.extend(send(irq, free=ready, flags=2))  # LATE alone permits progress
        assert release(first) == ((False, None) if fused else False)
        assert not wire.script and reader.pending is first and reader.cursor == 117
        with pytest.raises(StreamFault):
            reader.read()
    wire.script.extend(status(125, irq=irq))
    if not fused:
        assert release(first) is True
        wire.script.extend(status(125))
    wire.script.extend([*WRAPPED, *status(125)])
    confirmed, second = release(first) if fused else (True, reader.read())
    assert confirmed is True and reader.cursor == 125
    assert second == Batch(7, 125, tuple(range(125, 133)))
    assert reader.pending is second
    with pytest.raises(ValueError):
        release(first)


@pytest.mark.parametrize("applied", [False, True])
def test_unknown_write_outcome_and_sparse_retry(wire, stream, applied):
    reader, first, irq = stream
    release = reader.release_accepted_and_read
    wire.script.extend(send(irq, lost=True))
    with pytest.raises(OSError):
        release(first)
    assert reader.pending is first
    if not applied:
        wire.script.extend(send(irq))
        assert release(first) == (False, None)
    wire.script.extend(status(125, irq=irq))
    # Confirm without issuing a fresh ACK. Full batch here, sparse below.
    wire.script.extend([*WRAPPED, *status(125)])
    confirmed, second = release(first, min_words=8)
    assert confirmed and second.start == 125
    wire.script.extend(status(125, 134, irq=irq))
    if not irq:
        wire.script.append(rd(0x6004, 0x4000))
    wire.script.extend([ack(133), *status(133, 134, irq=irq)])
    assert release(second) == (False, None)
    assert release(second, min_words=8) == (True, None)
    assert reader.pending is None
    # A later call must see a fresh loss flag even with an unread tail.
    wire.script.extend(status(133, 134, flags=1))
    with pytest.raises(StreamFault):
        reader.read()


def test_invalid_input_has_no_io(stream):
    reader, first, _ = stream
    for batch, minimum in [(None, 1), (replace(first), 1), (first, 0), (first, 9)]:
        with pytest.raises(ValueError):
            reader.release_accepted_and_read(batch, min_words=minimum)
        assert reader.pending is first


def test_delayed_ack_and_lost_confirmation(wire, stream):
    reader, first, irq = stream
    release = reader.release_accepted_and_read
    # The command leaves HOST_IN but the lane has not published the new
    # cursor yet. A second request must be identical and cumulative.
    for _ in range(2):
        wire.script.extend(send(irq))
        assert release(first) == (False, None)
        assert reader.pending is first
    confirmation = status(125, irq=irq)
    wire.script.extend([confirmation[0], (confirmation[1][0], OSError())])
    with pytest.raises(OSError):
        release(first)
    assert reader.pending is first and reader.cursor == 117
    wire.script.extend([*confirmation, *WRAPPED, *status(125)])
    assert release(first) == (True, Batch(7, 125, tuple(range(125, 133))))


@pytest.mark.parametrize("stage", ["before", "confirmation", "after"])
@pytest.mark.parametrize("fault", ["overrun", "both_flags", "rearm", "owner", "regression"])
def test_fault_stops_delivery(wire, stream, stage, fault):
    reader, first, irq = stream
    release = reader.release_accepted_and_read
    if stage != "before":
        wire.script.extend(send(irq))
        assert release(first) == (False, None)
    if stage == "after":
        wire.script.extend([*status(125, irq=irq), *WRAPPED])
    if fault == "rearm":
        wire.script.append(rd(0x80A0, 133, 125, 8))
    else:
        released = 117 if stage == "before" else 125
        wire.script.extend(status(
            released + int(fault == "owner"), 132 if fault == "regression" else 133,
            irq=irq and stage != "after", flags={"overrun": 1, "both_flags": 3}.get(fault, 0),
        ))
    with pytest.raises(StreamFault):
        release(first)
    assert reader.pending is (None if stage == "after" else first)


def test_failed_successor_retry_does_not_ack_twice(wire, stream):
    reader, first, irq = stream
    wire.script.extend(send(irq))
    assert reader.release_accepted_and_read(first) == (False, None)
    wire.script.extend([*status(125, irq=irq), WRAPPED[0], (WRAPPED[1][0], OSError())])
    with pytest.raises(OSError):
        reader.release_accepted_and_read(first)
    assert reader.pending is None and reader.cursor == 125
    with pytest.raises(ValueError):
        reader.release_accepted_and_read(first)
    wire.script.extend([*status(125), *WRAPPED, *status(125)])
    assert reader.read() == Batch(7, 125, tuple(range(125, 133)))


def test_arm_end_is_confirmed_without_another_read(wire):
    ready = status(65534, 65535)
    done = status(65535, 65535)
    wire.script.extend([
        *ready, *ready, rd(0x809E, 42), *ready,
        *ready, rd(0x6004, 0x4000), ack(65535), *done, *done,
    ])
    reader = open_uart_ring(Host(wire), arm_id=7)
    final = reader.read()
    assert reader.release_accepted_and_read(final) == (False, None)
    assert reader.release_accepted_and_read(final) == (True, None)
    assert reader.ended
    with pytest.raises(EndOfArm):
        reader.read()
