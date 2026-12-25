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
use a clock of their own. The test checks every byte, and it fails if the three never overlapped. So far it has passed only
in simulation, with register models in place of the AMD blocks. The board run is planned for January.

## Limits

- The three share one connection from the host, and a byte that must wait there holds back the ones behind it. The host
  may send one UART byte per frame time, and one SPI byte ahead of the byte on the wire. In our first run it sent UART
  bytes faster, and SPI replies came late.
- An I²C read returns the last value that the host set, like a simple sensor.
- The chip is the target for SPI and I²C, not the controller.
- We did not look for the highest speeds, and there was no real device.

## Run it

```sh
make -C test_internal/chip SIM=verilator COCOTB_TEST_MODULES=test_all_three
```
