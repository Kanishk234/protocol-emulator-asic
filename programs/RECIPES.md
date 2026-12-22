# Run a protocol example

These recipes run released firmware against peers and checkers in the
independent digital model. The commands assume you have followed the
[development setup](../docs/DEVELOPMENT.md#environment) and activated
the project venv. Run them from the repository root.

## UART

[`uart.trw`](uart.trw) sends and receives 8N1 frames. The default image
uses `uo[0]` for TX and `ui[0]` for RX, at 115200 baud.

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
python -m pytest -q tools/kernels/tests/test_uart.py
```

Expect eight passing tests. The suite checks transmitted bytes, receives
a frame with a deliberately broken stop bit, and checks a loopback of
all 256 byte values. The [UART multicast demo](../docs/reports/demo/README.md)
uses two lanes so the host can capture received tokens while the echo
path sends valid bytes back.

The transmit path takes a byte from `HOST_IN` through `L0.I0`.
This reflex shifts the byte left, sets the stop bit from `r1`, and
sends the 10-bit word to `L0.O0`. U0 takes the word from that channel
and clocks it out least-significant bit first.

```text
slot: when I0 is DATA do SHOR O0 <- I0, f=0x11, deq
```

UART timing comes from the pin unit's configured bit period. The
lane handles the frame word without issuing an instruction for
each bit.

## SPI controller

[`spi_controller.trw`](spi_controller.trw) generates the clock and
chip select and exchanges bytes with a target. The example uses
`uo[0]` for SCK, `uo[1]` for MOSI, `uo[2]` for CS and `ui[0]` for MISO.

```sh
python -m pytest -q tools/kernels/tests/test_spi_controller.py -k 'mode0 or sigrok'
```

Expect four passing tests with sigrok installed. A reference target
checks the sent bytes and returns a known first byte followed by
the previous transmitted byte. The sigrok check decodes both
directions at 5 MHz.

## I²C memory target

[`i2c_target_eeprom.trw`](i2c_target_eeprom.trw) implements a volatile
256-byte memory with eight-byte page wrap. It uses SDA on `uio[0]`
and SCL on `uio[1]`. The model resolves both lines as open-drain
signals, and a reference controller initiates transfers.

```sh
python -m pytest -q tools/kernels/tests/test_i2c_target_eeprom.py -k memory_transactions
```

Expect eight passing tests across two addresses and four clock
profiles. The tests check address and data acknowledgement,
write/readback, repeated START and page wrap. The
[1 MHz ACK capture](../docs/reports/demo/i2c-ack.png) shows SDA low at
the ninth clock. [Memory target evidence](../docs/reports/PHASE3_I2C_MEMORY.md)

See the [protocol matrix](../docs/PROTOCOL_SUPPORT.md) for top-port RTL,
routed-netlist and other scenario evidence.
