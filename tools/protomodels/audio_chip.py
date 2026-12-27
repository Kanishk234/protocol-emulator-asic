"""Reference model of the I2C port of the ADAU1761 audio chip: a 16-bit register number, then values.

Written from the Linux driver's register map, not from TRIPWIRE firmware. step() works as in protomodels.i2c.
"""

from protomodels.i2c import I2CTarget


class AudioChip(I2CTarget):
    def __init__(self, addr=0x3B):
        super().__init__(addr)
        self.registers, self.pointer, self.writes, self._taken = {}, 0, [], 0

    def step(self, scl, sda):
        starts = len(self.log)
        result = super().step(scl, sda)
        if len(self.log) > starts:                              # START, STOP or an address: a new message begins
            self._taken = len(self.received)
            self.read_data = [self.registers.get(self.pointer + i, 0) for i in range(8)]
        message = self.received[self._taken:]
        if len(message) >= 2 and len(message) != getattr(self, "_seen", 0):
            self.pointer = message[0] << 8 | message[1]
            if len(message) > 2:
                register = self.pointer + len(message) - 3
                self.registers[register] = message[-1]
                self.writes.append((register, message[-1]))
        self._seen = len(message)
        return result
