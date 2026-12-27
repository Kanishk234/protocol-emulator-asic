"""Reference HDMI-CEC device, for example a TV, on an open-drain wire with a pull-up.

Written from the HDMI 1.3a specification, supplement 1 (CEC), not from TRIPWIRE firmware:
- Start bit: low for 3.7 ms (3.5 to 3.9), 4.5 ms in all (4.3 to 4.7).
- Data bit: 2.4 ms (2.05 to 2.75). A 1 is low for 0.6 ms (0.4 to 0.8), a 0 for 1.5 ms (1.3 to 1.7).
  A receiver looks at the wire 1.05 ms after the falling edge.
- A block is 8 bits, highest first, then EOM and ACK. The device that a block is for pulls ACK low within
  0.35 ms of the falling edge. Everybody else leaves it, and also to a message for everyone (15).
- Before a new frame the wire must be quiet for 5 bit times since the last bit began, 7 after an own frame,
  and 3 before a repeat.
- A sender lets go as soon as it sees a 0 where it sends a 1, up to the end of the sender's address.
Clock-level: step(bus) -> release (1) or pull low (0), with `us` clocks per microsecond.
"""

BIT = 2400


class CecDevice:
    def __init__(self, address=0, us=50, respond=None, accept=lambda frame: True):
        self.address, self.us, self.respond, self.accept = address, us, respond, accept
        self.frames = []                # complete frames seen on the wire: (bytes, [ACK bit of each block])
        self.errors = []                # broken timing rules of the other side
        self.sent = []                  # (frame, "ok" / "nack" / "lost")
        self.queue = []                 # frames to send: bytes, header first
        self.drive = 1
        self._t = 0
        self._prev = 1
        self._fall = -10 ** 9
        self._own_fall = False
        self._sample = self._release = None
        self._bits = None               # None: outside a frame
        self._blocks, self._acks = [], []
        self._start = False
        self._tx = None                 # [frame, bits, index]
        self._next = None               # time of our next falling edge
        self._gap = 5

    # ------------------------------------------------------------- receive
    def _edge_down(self, t):
        if self._fall >= 0 and not self._own_fall:
            period = (t - self._fall) / self.us
            if self._start and not 4300 <= period <= 4700:
                self.errors.append(("start length", period))
            elif self._bits is not None and not self._start and not 2050 <= period <= 2750:
                self.errors.append(("bit length", period))
        self._fall, self._own_fall = t, self._tx is not None and self.drive == 0
        self._start = False
        self._sample = t + 1050 * self.us
        if (self._bits is not None and len(self._bits) == 9 and self._tx is None and self._mine()):
            self.drive, self._release = 0, t + 1500 * self.us

    def _mine(self):
        first = self._blocks[0] if self._blocks else sum(b << (7 - i) for i, b in enumerate(self._bits[:8]))
        return first & 15 == self.address != 15 and self.accept(self._blocks)

    def _edge_up(self, t):
        low = (t - self._fall) / self.us
        if low > 3000:
            if self._tx is None and not 3500 <= low <= 3900:
                self.errors.append(("start low", low))
            self._bits, self._blocks, self._acks, self._start = [], [], [], True
            self._sample = None
        elif self._bits is not None and not (0.4e3 <= low <= 0.85e3 or 1.3e3 <= low <= 1.7e3):
            self.errors.append(("bit low", low))

    def _bit(self, bit):
        if self._bits is None:
            return
        self._bits.append(bit)
        if len(self._bits) < 10:
            return
        self._blocks.append(sum(b << (7 - i) for i, b in enumerate(self._bits[:8])))
        self._acks.append(self._bits[9])
        last, self._bits = self._bits[8], []
        if last:
            frame, self._bits = bytes(self._blocks), None
            self.frames.append((frame, self._acks))
            if self._tx is None and self.respond and frame[0] & 15 in (self.address, 15):
                self.queue += self.respond(frame) or []

    # ------------------------------------------------------------- send
    def _begin(self, t):
        frame = self.queue[0]
        bits = []
        for i, byte in enumerate(frame):
            bits += [byte >> (7 - b) & 1 for b in range(8)] + [int(i == len(frame) - 1), 1]
        self._tx = [frame, bits, -1]
        self._next = t

    def _end(self, result):
        self.sent.append((self.queue.pop(0), result))
        self._tx = self._next = None
        self._gap = 7

    def step(self, bus):
        t, us = self._t, self.us
        if self._prev and not bus:
            self._edge_down(t)
        elif bus and not self._prev:
            self._edge_up(t)
        if self._sample == t:
            self._sample = None
            tx = self._tx
            self._bit(bus)
            if tx and tx[2] >= 0:
                index = tx[2]
                if index % 10 == 9:
                    if bus != int(tx[0][0] & 15 == 15):
                        self._end("nack")
                    elif index == len(tx[1]) - 1:
                        self._end("ok")
                elif bus != tx[1][index]:
                    self._end("lost")
        if self._release is not None and t >= self._release:
            self.drive, self._release = 1, None
        if self._tx and self._next is not None and t >= self._next:
            self.drive = 0
            if self._tx[2] == -1 and self._bits is None and not self._own_start:
                self._own_start = True
                self._release, self._next = t + 3700 * us, t + 4500 * us
            else:
                self._tx[2] += 1
                low = 600 if self._tx[1][self._tx[2]] else 1500
                self._release = t + low * us
                self._next = t + BIT * us if self._tx[2] < len(self._tx[1]) - 1 else None
        elif self._tx is None:
            self._own_start = False
            if self.queue and bus and t - self._fall >= self._gap * BIT * us:
                self._begin(t)
        if self._bits is not None and self._tx is None and t - self._fall > 6000 * us:
            self._bits = None           # the sender gave up
            self._gap = 5
        self._prev = bus
        self._t += 1
        return self.drive

    _own_start = False
