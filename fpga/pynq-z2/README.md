# PYNQ-Z2 build

One bitstream holds the full TRIPWIRE design. The board's ARM processor
loads firmware into it over the chip's real host SPI port, so changing
protocol means loading new firmware, not a new bitstream.

```sh
source .venv/bin/activate
scripts/check_pynq_adapter.sh
python scripts/build_pynq_z2.py
```

The first script simulates the board adapter. The second needs Vivado
with Zynq-7000 support and writes the `.bit`, `.hwh`, reports and hashes
to `build/pynq-z2-vivado-*/`.

## Processor side

| Block | Address | Use |
| --- | --- | --- |
| AXI Quad SPI | `0x41E00000` | Host SPI. Use mode 0, MSB first, manual chip select. SCK is 3.125 MHz |
| AXI GPIO channel 1 | `0x41200000` | Bit 0: 0 holds the core in reset, 1 runs it. Starts at 0 |
| AXI GPIO channel 2 | `0x41200008` | Bit 0: IRQ. Bit 1: core running |

The 50 MHz core clock is FCLK0 from the processor. Reset the core before
each firmware load. BTN0 also resets it.

## Pmod B: protocol pins

| Pin | FPGA | Signal | Pin | FPGA | Signal |
| --- | --- | --- | --- | --- | --- |
| 1 | W14 | `ui0` | 7 | V16 | `uio0` |
| 2 | Y14 | `uo1` | 8 | W16 | `ui2` |
| 3 | T11 | `ui1` | 9 | V12 | `uio1` |
| 4 | T10 | `uo0` | 10 | W13 | `uo2` |

Pins 5 and 11 are ground, 6 and 12 are 3.3 V. Use 3.3 V signals only.
I²C needs external pull-ups to 3.3 V on `uio0` and `uio1`.

The `uo` pins are released during reset. After reset, any `uo` pin that
the loaded firmware does not use drives low, so disconnect an SPI flash
from `uo2` before loading firmware that does not own its chip select.

## Pmod A: logic analyzer outputs

| Pin | Signal | Pin | Signal |
| --- | --- | --- | --- |
| 1 | Host CS_n | 7 | IRQ |
| 2 | Host SCK | 8 | Core reset_n |
| 3 | Host MOSI | 9 | `uo4` |
| 4 | Host MISO | 10 | `uo7` |

Leave the Raspberry Pi header empty because it shares these pins.

## Run it from Jupyter

```sh
python scripts/package_pynq_z2.py build/pynq-z2-vivado-XXXX
```

Upload the resulting `tripwire_pynq.zip` to Jupyter, unzip it on the board
and open `tripwire/tripwire_bringup.ipynb`. It checks the chip ID, loads the
UART firmware and runs a loopback test with one jumper wire.

## LEDs

LED0 blinks with the core clock, LED1 shows the core is out of reset,
LED2 shows IRQ and LED3 shows host SPI activity.
