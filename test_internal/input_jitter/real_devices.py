"""Loaded before each test module by scripts/input_jitter.sh. When inputs do not keep to the chip's clock, two things in our test
devices do not hold any more:

- The I2C device changes SDA in the clock after SCL falls. A chip that sees SCL a clock late then sees SDA change first, which
  means START or STOP. Real devices wait: the I2C specification asks for up to 300 ns. Here it is I2C_HOLD clocks (3, 60 ns).
- The SWD test starts at 6 clocks per bit (8.3 MHz), where one clock more or less is too much. Here it starts at 7.
"""
import os

import chiplib
from protomodels.i2c import I2CTarget

HOLD = int(os.environ.get('I2C_HOLD', '3'))


def step(self, scl, sda, _step=I2CTarget.step):
    scl_out, sda_out = _step(self, scl, sda)
    coming = self.__dict__.setdefault('coming', [1] * HOLD)
    coming.append(sda_out)
    return scl_out, coming.pop(0)


async def load(p, program, run=True, _load=chiplib.load, **params):
    if program == 'swd' and params.get('PERIOD') == 6:
        params['PERIOD'] = 7
    return await _load(p, program, run=run, **params)


I2CTarget.step = step
chiplib.load = load
