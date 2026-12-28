# UART, SPI and I²C at the same time

[`uart_spi_i2c.trw`](../../programs/uart_spi_i2c.trw) runs three protocols on the frozen v1.1.0 chip at once: a UART, an
SPI target and an I²C target. Each one sends and receives. It is firmware only, written on December 25.

It uses 18 of 24 slots, all four pin units and 56 of 512 SRAM words. Lane 0 answers the I²C bus and frames the UART
bytes. Lane 1 collects what arrives for the host. One pin unit does both directions of SPI, because it can drive one pin
and listen on another.

## What was tested

Three simulated partners run at the same time, each from its own model of the protocol. In every case the UART carries
13 bytes in and 8 out, SPI 10 bytes each way, and I²C 6 bytes in and 6 out. All bytes must be right, no pin unit may
report a loss, and the I²C half must ignore a message for another address.

| Case | UART | SPI | I²C | All three active together | RTL | Routed netlist |
| --- | --- | --- | --- | --- | --- | --- |
| Slow | 115,200 | 167 kHz | 100 kHz | 23,850 clocks | Pass | Not run |
| Fast | 115,200 | 200 kHz | 400 kHz | 19,875 clocks | Pass | Pass |
| Fast, SPI starts later | 115,200 | 200 kHz | 400 kHz | 19,875 clocks | Pass | Not run |
| Fast, I²C starts later | 115,200 | 200 kHz | 400 kHz | 18,932 clocks | Pass | Not run |

The netlist is the submitted one, with functional cells and no delays, run by hand. The RTL cases run in the `unit`
workflow, where sigrok also decodes the SPI and I²C pins.

## On the FPGA

`partners.three_at_once` runs the same program on the PYNQ-Z2 against the AMD UART, SPI and I²C blocks in the FPGA. They
use a clock of their own. The test checks every byte, and it fails if the three never overlapped.

On December 25, 2026 it passed on the board, 141 times out of 141. In each of the 2,256 rounds, UART, SPI and I²C were
active at the same time, and every byte was right in both directions.

It did not work at first:

- Python started the three one after the other, so they did not overlap. Now it prepares the SPI bytes first.
- Then about 1 round in 70 lost an SPI byte. Our FPGA host read the chip with SCK at clk/10, which was too slow when
  bytes from all three arrived together. The chip reported the loss in its flags. At clk/8, the chip's limit, it is gone.

So a host must keep up. If it leaves a byte waiting for about 40 µs here, the next one can be lost. Our FPGA host cannot
keep up with I²C at 400 kHz: then only 17 of 79 runs passed. The board result above is for I²C at 100 kHz, UART at 115,200
baud and SPI at 186 kHz.

## Limits

- The three share one connection from the host, and a byte that must wait there holds back the ones behind it. The host
  may send one UART byte per frame time, and one SPI byte ahead of the byte on the wire. In our first run it sent UART
  bytes faster, and SPI replies came late.
- An I²C read returns the last value that the host set, like a simple sensor.
- The chip is the target for SPI and I²C, not the controller.
- **Non-stop traffic loses SPI bytes.** All three share one output to the host, and the simulated host takes about 530
  clocks for each item. When bytes of all three arrive together, they wait behind each other, and the next SPI byte can come
  too soon. We sent 1,000 SPI bytes without a pause, with UART and I²C at 100 kHz also sending all the time, from ten
  starting points for each speed:

  | SPI | Runs with a loss | SPI bytes lost of 1,000 | UART bytes lost | I²C bytes lost |
  | --- | --- | --- | --- | --- |
  | 417 kHz | 10 of 10 | 2 to 7 | none | none |
  | 556 kHz | 10 of 10 | 17 to 22 | none | none |
  | 625 kHz | 10 of 10 | 62 to 71 | 2 to 5 of 149 | none |
  | 781 kHz | 10 of 10 | 127 to 128 | 115 to 117 of 120 | none |

  The chip raised its overrun flags in every run. The test is in
  [pull request #36](https://github.com/Kanishk234/protocol-emulator-asic/pull/36) ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52238349487), v1.1.0 RTL, both simulators agree). An
  earlier version of this page said that nothing is lost up to 556 kHz. That came from one short run for each speed. We did
  not look for a speed without any loss. The runs in the table above, with pauses between messages, lose nothing.
- The devices on the board were blocks in the same FPGA, not separate chips.

## Run it

```sh
make -C test_internal/chip SIM=verilator COCOTB_TEST_MODULES=test_all_three
```
