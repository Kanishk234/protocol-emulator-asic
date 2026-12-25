# Random draws: protocols we did not pick

Two draws, each with its own pool and results: [first](#first-draw-sigroks-decoders),
[second](#second-draw-modern-widely-used-protocols).

# First draw: sigrok's decoders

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

Round 6758002 gave `de7e0c5fe816221e1e242ec1c041a44a2981c59e264f101529438cb37420e0dc`. Drawn, in order:
parallel, t55xx, gpib, dsi, wiegand, usb_power_delivery, rc_encode, dcf77. Work has started.

# Second draw: modern, widely used protocols

The first pool came from sigrok, which has many old protocols. This one has protocols found in current
phones, computers, cars, buildings, drones and industry. The hardware is still v1.1.0, unchanged. These rules
were pushed before the draw too.

## Pool

We chose this pool ourselves, knowing the chip, so it is less neutral than the first. To limit that, the
role and speed of each protocol are fixed here, before the draw. The rules for the list:

- We have no firmware for it, and it was not drawn the first time.
- It has a definition of its own on the wires. Payloads carried by UART, I²C, SPI or CAN frames do not count,
  unless the wire settings are special.
- New speeds or options of a protocol we already run do not count. That took out USB full speed and bidirectional
  DShot.
- It needs at most 100 Mbit/s per wire, and digital pins or a common transceiver.

| Name | Role and speed we must show |
| --- | --- |
| `camera_dvp` | Receiver: capture one line of 8-bit pixels with PCLK at 10 MHz or more, HREF and VSYNC |
| `can_fd` | Node: receive one CAN FD frame with 16 data bytes, 500 kbit/s and 2 Mbit/s, and acknowledge it |
| `cjtag` | Probe: switch to OScan1 and read IDCODE |
| `dynamixel_2` | Controller: ping one servo on a half-duplex wire at 1 Mbaud, with CRC-16 |
| `espi` | Controller: GET_CONFIGURATION with CRC at 20 MHz, single I/O |
| `ethernet_10base_t1s` | Send one 64-byte frame with 4B/5B and differential Manchester code at 10 Mbit/s |
| `hub75` | Drive one row pair of a 64x32 RGB panel: 6 data lines, clock, latch, enable and address |
| `hyperbus` | Controller: one register read at 10 MHz or more |
| `i3c_sdr` | Controller: broadcast CCC with ACK, then a private write with parity bits, push-pull at 12.5 MHz |
| `io_link` | Master: wake-up pulse and one type 0 M-sequence with checksum at 38.4 kbaud (COM2) |
| `iso7816` | Reader: receive the answer to reset and send one T=0 command header, with parity and error signal |
| `knx_tp` | Bus device: send one telegram at 9600 bit/s with collision detection, and read the acknowledgement |
| `opentherm` | Boiler controller: send a request and check the answer, 1 kbit/s Manchester |
| `profibus_dp` | Station: answer an FDL status request at 1.5 Mbaud, 8E1, with checksum and direction control |
| `qspi_flash` | Controller: fast read quad output (0x6B) from a flash at 10 MHz or more |
| `rffe` | Controller: register write with parity at 1 MHz or more |
| `rmii` | MAC side: send one 64-byte frame at 50 MHz |
| `sbus` | Receiver: one 25-byte frame, 100 kbaud, 8E2, inverted, to 16 channels |
| `soundwire` | Controller: frame sync and one register write |
| `spmi` | Controller: register write and read with parity at 1 MHz or more |
| `swo` | Probe: receive ITM packets in the Manchester format at 1 Mbit/s or more |
| `updi` | Programmer: SYNCH, LDCS and STCS with ACK at 100 kbaud or more |

Some of these may not fit: they need more wires or more speed than the chip has. They stay in.

## Draw

The first 8, in the order of `SHA-256(randomness:name)`, with [drand](https://drand.love) round **6758042**,
published on 2026-12-25 04:18:00 UTC. Run `python scripts/random_draw.py 2`.

## What counts

The same four results as in the first draw: pass, partial, does not fit, not done. Sigrok has no decoder for most of
these protocols. So here a pass needs a test peer written from the public description, not from our firmware,
and sigrok only where it has a decoder. The chip-level Verilog test must do the whole role in the table.

Nothing is redrawn, and every result is listed here.

## Results

Round 6758042 gave `243dd2463f3e9f1a66209fd58cfbb2dabe93d19d7aef83a21010bc3a5fe286ea`. Drawn, in order:
camera_dvp, sbus, dynamixel_2, i3c_sdr, swo, espi, cjtag, profibus_dp. Work has started.
