"""Opt-in v1 compound-word adapter for the rolling UART profile.

The alias reads the three metadata SRAM words in the ordinary order, then
samples direct sticky per-unit flags and HOST_IN readiness in its fourth
word. The marker is a capability/version check, never an arm identifier.
The observation is ordered, not an instantaneous multiword latch.
"""

from tripwire_spec import HOST_COMPOUND, HOST_MAP, TAGS

META_OFFSET = 160  # UART rolling profile's commit/release/epoch table.


def compound_callbacks(host, *, arm_id):
    """Return the P1 snapshot and immediate release probe callbacks.

    The caller must exclusively own HOST_IN, preserve arm identity, avoid
    external flag clears and maintain the accepted-batch release contract.
    A missing or unknown alias version fails closed, with no fallback reads.
    """
    from host.rolling_core import Snapshot, StreamFault
    from host.host import MalformedReply

    alias = HOST_MAP["compound_status"][0] + META_OFFSET
    c = HOST_COMPOUND

    def read_compound():
        try:
            words = host.read(alias, 4, strict=True)
        except MalformedReply as exc:
            raise StreamFault("malformed compound status response") from exc
        if len(words) != 4 or any(type(w) is not int or not 0 <= w <= 0xffff for w in words):
            raise StreamFault("malformed compound status response")
        commit, released, actual, status = words
        if status & c["mask"] != c["signature"]:
            raise StreamFault("unsupported compound status version")
        if actual != arm_id:
            raise StreamFault("wrong firmware arm ID")
        return Snapshot(actual, commit, released, bool(status & (1 << c["overrun"]))), status

    def snapshot():
        state, _ = read_compound()
        return state

    def send_ready(epoch, cursor):
        if epoch != arm_id:
            raise StreamFault("wrong firmware arm ID")
        host.write(HOST_MAP["host_in"][0] + TAGS["CTRL"], [cursor])

    def release_probe():
        state, status = read_compound()
        ready = bool(status & (1 << c["host_in"]))
        return state, send_ready if ready else None

    return snapshot, release_probe
