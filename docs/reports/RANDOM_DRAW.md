# Random draw: protocols we did not pick

We wrote these rules, and pushed them, before the draw. The hardware is v1.1.0 and stays unchanged.

## Pool

libsigrokdecode 0.5.3 has 59 decoders that read wires directly. We took out:

- 22 that our programs already covered: am230x, can, dali, dmx512, graycode, i2c, i2s, ir_nec, ir_rc5, ir_rc6,
  jtag, mdio, microwire, morse, onewire_link, ps2, pwm, rgb_led_ws281x, spi, stepper_motor, swd, uart
- usb_signalling, which the USB demo covers
- 7 that are measuring tools or displays, not protocols: counter, guess_bitrate, jitter, ook, seven_segment,
  signature, timing
- ieee488, which is the same bus as gpib

The other 28 are in [`scripts/random_draw.py`](../../scripts/random_draw.py). Some of them need more wires
or more speed than the chip has. We left them in.

## Draw

The first 8 are drawn, in the order of `SHA-256(randomness:name)`. The randomness is
[drand](https://drand.love) round **6758002**, which is published on 2026-12-25 03:58:00 UTC. Nobody knows it before.

## What counts

- **Pass:** a program on the unchanged Verilog, loaded through the host pins, does one useful role of the
  protocol at a standard speed. A test peer or decoder written from the protocol's description must agree.
  Sigrok's decoder must agree too.
- **Partial:** it works, but misses a part that the role needs, or one of the two judges is missing.
- **Does not fit:** we say which limit of the chip stops it.
- **Not done:** we did not finish it.

Nothing is redrawn, and every result is listed here.

## Results

Not drawn yet.
