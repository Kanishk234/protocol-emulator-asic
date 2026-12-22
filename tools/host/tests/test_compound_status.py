"""Independent v1 wire frames and end-to-end opt-in Reader behavior."""
from collections import deque

import pytest

from host import Host
from host.rolling_core import Batch, StreamFault, open_uart_ring


def read(addr, *words):
    request = addr.to_bytes(3, "big") + bytes(1 + 2 * len(words))
    reply = bytes(4) + b"".join(w.to_bytes(2, "big") for w in words)
    return request, reply


def state(released=117, committed=133, epoch=7, ready=True, flags=0):
    return read(0x90a0, committed, released, epoch, 0xa000 | (0x1000 if ready else 0) | flags)


def ack(end, response=bytes(5)):
    return bytes.fromhex("806001") + end.to_bytes(2, "big"), response


FIRST = read(0x8095, *range(117, 125))
WRAP = [read(0x809d, 125, 126, 127), read(0x8020, *range(128, 133))]


class Wire:
    def __init__(self, frames):
        self.frames = deque(frames)

    def __call__(self, request):
        assert self.frames, f"unexpected transfer: {request.hex()}"
        expected, reply = self.frames.popleft()
        assert request == expected
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def wire():
    bus = Wire([])
    yield bus
    assert not bus.frames, "not all expected transfers occurred"


@pytest.fixture
def reader(wire):
    # Late and unrelated overrun bits may be present without U0 loss.
    wire.frames.extend([state(), state(flags=(1 << 6) | (1 << 1)), FIRST, state()])
    r = open_uart_ring(Host(wire), arm_id=7, burst=8, compound_status=True)
    assert r.read() == Batch(7, 117, tuple(range(117, 125)))
    return r


@pytest.mark.parametrize("mode", [0, 0x2000, 0xc000])
def test_old_or_unknown_capability_fails_without_write(wire, mode):
    wire.frames.append(read(0x90a0, 133, 117, 7, mode))
    with pytest.raises(StreamFault, match="compound status version"):
        open_uart_ring(Host(wire), arm_id=7, compound_status=True)


@pytest.mark.parametrize("malformed", ["short", "long", "nonbytes"])
def test_malformed_reply_fails_before_reader_exists(wire, malformed):
    request, reply = state()
    bad = {"short": reply[:-1], "long": reply+b"\x00", "nonbytes": None}[malformed]
    wire.frames.append((request, bad))
    with pytest.raises(StreamFault, match="malformed compound status response"):
        open_uart_ring(Host(wire), arm_id=7, compound_status=True)


def test_malformed_post_payload_response_vetoes_successor(wire, reader):
    batch = reader.pending
    wire.frames.extend([state(), ack(125)])
    assert reader.release_accepted_and_read(batch) == (False, None)
    wire.frames.extend([state(released=125), *WRAP])
    request, reply = state(released=125)
    wire.frames.append((request, reply+b"\x00"))
    with pytest.raises(StreamFault, match="malformed compound status response"):
        reader.release_accepted_and_read(batch)
    assert reader.pending is None and reader.cursor == 125


def test_legacy_read_unchanged_and_strict_valid_reply(wire):
    request, reply = state()
    wire.frames.extend([(request, reply+b"\x00"), (request, reply)])
    host=Host(wire)
    assert host.read(0x90a0,4) == [133,117,7,0xb000]
    assert host.read(0x90a0,4,strict=True) == [133,117,7,0xb000]


@pytest.mark.parametrize("fused", [False, True])
@pytest.mark.parametrize("irq", [False, True])
def test_busy_confirm_wrap_and_dependency(wire, fused, irq):
    wire.frames.extend([state(), state(), FIRST, state()])
    r = open_uart_ring(Host(wire), arm_id=7, burst=8, compound_status=True, irq_release=irq)
    batch = r.read()
    release = r.release_accepted_and_read if fused else r.release_accepted
    for ready in (False, True):
        wire.frames.append(state(ready=ready, flags=1 << 6))
        if ready:
            wire.frames.append(ack(125))
        assert release(batch) == ((False, None) if fused else False)
        assert r.pending is batch and r.cursor == 117
    wire.frames.append(state(released=125))
    if not fused:
        assert release(batch) is True
        wire.frames.append(state(released=125))
    wire.frames.extend([*WRAP, state(released=125)])
    actual = release(batch) if fused else (True, r.read())
    assert actual == (True, Batch(7, 125, tuple(range(125, 133))))


@pytest.mark.parametrize("applied", [False, True])
def test_lost_ack_and_confirmation_are_idempotent(wire, reader, applied):
    batch = reader.pending
    wire.frames.extend([state(), ack(125, OSError("write reply lost"))])
    with pytest.raises(OSError):
        reader.release_accepted_and_read(batch)
    assert reader.pending is batch and reader.cursor == 117
    if not applied:
        wire.frames.extend([state(), ack(125)])
        assert reader.release_accepted_and_read(batch) == (False, None)
    request, _ = state(released=125)
    wire.frames.append((request, OSError("confirmation unavailable")))
    with pytest.raises(OSError):
        reader.release_accepted_and_read(batch)
    assert reader.pending is batch
    wire.frames.extend([state(released=125), *WRAP, state(released=125)])
    assert reader.release_accepted_and_read(batch) == (True, Batch(7, 125, tuple(range(125, 133))))


@pytest.mark.parametrize("stage", ["before", "confirm", "post_payload"])
@pytest.mark.parametrize("fault", ["loss", "epoch", "owner", "regression", "version"])
def test_fault_veto_preserves_pending_boundary(wire, reader, stage, fault):
    batch = reader.pending
    if stage != "before":
        wire.frames.extend([state(), ack(125)])
        assert reader.release_accepted_and_read(batch) == (False, None)
    released = 117 if stage == "before" else 125
    if stage == "post_payload":
        wire.frames.extend([state(released=125), *WRAP])
    if fault == "version":
        wire.frames.append(read(0x90a0, 133, released, 7, 0))
    else:
        wire.frames.append(state(
            released=released + (fault == "owner"),
            committed=132 if fault == "regression" else 133,
            epoch=8 if fault == "epoch" else 7,
            flags=1 if fault == "loss" else 0,
        ))
    with pytest.raises(StreamFault):
        reader.release_accepted_and_read(batch)
    assert reader.pending is (None if stage == "post_payload" else batch)


def test_successor_failure_retries_read_no_another_release(wire, reader):
    batch = reader.pending
    wire.frames.extend([state(), ack(125)])
    assert reader.release_accepted_and_read(batch) == (False, None)
    wire.frames.extend([state(released=125), WRAP[0], (WRAP[1][0], OSError())])
    with pytest.raises(OSError):
        reader.release_accepted_and_read(batch)
    assert reader.cursor == 125 and reader.pending is None
    wire.frames.extend([state(released=125), *WRAP, state(released=125)])
    assert reader.read() == Batch(7, 125, tuple(range(125, 133)))
