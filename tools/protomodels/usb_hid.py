"""Reference USB low-speed host for a boot keyboard. Extends usb.py with what a real PC does on the wire.

Written from USB 2.0 (7.1.7.5 reset, 7.1.7.1 low-speed keep-alive, 8.5.3 control transfers, 9.4 requests) and
HID 1.11 (appendix B.1 boot keyboard), not from TRIPWIRE firmware.

- `reset(ms)`: SE0 for that long, then the 10 ms recovery shortened to `recovery` bit times.
- Keep-alive: SE0 for 2 bits, then J, once per frame. Here before every `keepalive_every`th transaction group,
  because full 1 ms frames would only add idle time.
- `request(...)`: any control request, with STALL told apart from no answer.
- `poll(addr)`: one IN on endpoint 1. DATA is checked for CRC-16 and toggle, and acknowledged unless `drop_ack`.
"""

from .usb import ACK, DATA0, DATA1, IN, J, NAK, OUT, SE0, SETUP, USBLSHost, crc16, data_packet, token

STALL = 0x1E


class USBKeyboardHost(USBLSHost):
    def __init__(self, bit_clocks=50e6 / 1.5e6, keepalive=True):
        self.keepalive, self.toggle1, self.results = keepalive, 0, []
        super().__init__(bit_clocks)

    def reset(self, ms=0.1, recovery=60):
        self._ops.append(("reset", ms, recovery))

    def request(self, addr, setup):
        self._ops.append(("request", addr, list(setup)))

    def poll(self, addr, endp=1, drop_ack=False):
        self._ops.append(("poll", addr, endp, drop_ack))

    def idle(self, bits):
        self._ops.append(("idle", bits))

    def _alive(self):
        if self.keepalive:
            self.oe = 1
            self.drive = SE0
            yield from self._wait(2 * self.T)
            self.drive = J
            yield from self._wait(self.T)
            self.oe = 0
            yield from self._gap()

    def _request(self, addr, setup):
        """("ok", data), ("stall",) or ("none", stage)."""
        length = setup[6] | setup[7] << 8
        reading = bool(setup[0] & 0x80 and length)
        assert reading or length == 0, "OUT data stages are not modelled"
        yield from self._send(token(SETUP, addr, 0))
        yield from self._gap()
        yield from self._send(data_packet(DATA0, setup))
        hs = yield from self._recv()
        if hs is None or hs[1] != ACK:
            return ("none", "setup")
        got, toggle, naks = [], 1, 0
        while True:
            yield from self._gap()
            yield from self._alive()
            yield from self._send(token(IN, addr, 0))
            pkt = yield from self._recv()
            if pkt is None:
                return ("none", "in")
            if pkt[1] == NAK:
                naks += 1
                if naks > 20:
                    return ("none", "nak")
                continue
            if pkt[1] == STALL:
                return ("stall",)
            payload = pkt[2:-2]
            if crc16(payload) != (pkt[-2] | pkt[-1] << 8) or pkt[1] != (DATA1 if toggle else DATA0):
                return ("none", "bad data")
            yield from self._gap()
            yield from self._send([0x80, ACK])
            got += payload
            toggle ^= 1
            if len(payload) < 8 or len(got) >= length:
                break
        if reading:
            yield from self._gap()
            yield from self._send(token(OUT, addr, 0))
            yield from self._gap()
            yield from self._send(data_packet(DATA1, []))
            hs = yield from self._recv()
            if hs is None or hs[1] != ACK:
                return ("none", "status")
        return ("ok", got)

    def _poll(self, addr, endp, drop_ack):
        yield from self._send(token(IN, addr, endp))
        pkt = yield from self._recv()
        if pkt is None:
            return ("none",)
        if pkt[1] == NAK:
            return ("nak",)
        if pkt[1] == STALL:
            return ("stall",)
        payload = pkt[2:-2]
        if crc16(payload) != (pkt[-2] | pkt[-1] << 8):
            return ("bad crc",)
        fresh = pkt[1] == (DATA1 if self.toggle1 else DATA0)
        yield from self._gap()
        if not drop_ack:
            yield from self._send([0x80, ACK])
            self.toggle1 ^= fresh
        return ("report" if fresh else "repeat", payload)

    def _run(self):
        yield
        self.results = []
        while True:
            if not self._ops:
                yield
                continue
            op = self._ops.pop(0)
            yield from self._wait(10 * self.T)
            if op[0] == "reset":
                self.oe, self.drive = 1, SE0
                yield from self._wait(op[1] * 1500 * self.T)
                self.oe, self.drive = 0, J
                self.toggle1 = 0
                yield from self._wait(op[2] * self.T)
                self.results.append(("reset",))
                continue
            if op[0] == "idle":
                yield from self._wait(op[1] * self.T)
                self.results.append(("idle",))
                continue
            yield from self._alive()
            if op[0] == "request":
                self.results.append((yield from self._request(op[1], op[2])))
                if op[2][:2] == [0x00, 9]:
                    self.toggle1 = 0                         # SET_CONFIGURATION: data toggles restart
            else:
                self.results.append((yield from self._poll(*op[1:])))
