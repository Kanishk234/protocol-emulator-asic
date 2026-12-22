# TRIPWIRE

TRIPWIRE is a programmable stand-in for the device at the other end of a wire. Load firmware to make it answer I²C memory reads, respond to SPI flash commands, or echo UART traffic while a host records it. We built it for the Jane Street Protocol Emulator ASIC Competition on Tiny Tapeout’s IHP 130 nm process.

[Download v1.0](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.0) ·
[View the chip layout](https://kanishk234.github.io/protocol-emulator-asic/) ·
[Read the datasheet](docs/info.md)

## Why we built it this way

When you’re bringing up a controller, you often need the device on the other end to respond a certain way. A memory read should return a known byte. A test should be able to reproduce an awkward transaction. Sometimes you want to watch the exchange while the response is still happening. TRIPWIRE lets you set up those behaviors in firmware on one chip.

Timing and response are handled in different parts of the chip. A **pin unit** samples or drives a signal on a programmed schedule. It sends events or data as messages called **tokens**. A **lane** can act when its input token and output space are ready. Its short instructions are already in place when the event arrives. Longer operations, such as fetching the next memory byte, can run as routines in shared SRAM.

A channel can deliver the same token to more than one destination. That lets a lane respond while the host collects a copy of the event. Together, those mechanisms let firmware control *when* a signal changes, *what* response follows, and *who* gets to observe it. [Walk through the architecture](docs/guides/architecture.md).

## What you can do with it

| Firmware | What it lets you try |
| --- | --- |
| [I²C memory target](programs/i2c_target_eeprom.trw) | Test a controller against known data and exercise read, write, and repeated START using volatile on-chip SRAM. |
| [SPI flash target](programs/spi_target_flash.trw) | Serve a host-loaded byte window in response to READ and FAST_READ commands. |
| [UART echo and capture](programs/uart_bridge_capture.trw) | Echo valid bytes while the host collects received data and framing status. |

The [protocol matrix](docs/guides/protocols.md) covers other demonstrated workloads and identifies the tests and conditions for each.

## What we delivered

| Evidence | Result |
| --- | --- |
| ASIC release | The 50 MHz design fits 8×4 Tiny Tapeout tiles, with 44,157 standard cells and 57.73% reported utilization. Official hardening, precheck, gate-level tests, and viewer passed. [Release qualification](docs/reports/PHASE6_RELEASE_CANDIDATE.md) |
| Protocol tests | UART TX, SPI controller, and I²C controller passed the official top-port gate-level tests. [Protocol evidence](docs/guides/protocols.md) |
| Model and RTL comparison | The recorded campaign compared 100 million clocks with zero differences. [Verification report](docs/reports/VERIFICATION_REPORT.md) |
| FPGA build | Vivado produced a Basys 3 bitstream and met the 50 MHz timing constraint. [Build receipt](docs/reports/PHASE6_RELEASE_CANDIDATE.md#full-design-fpga-result) |

The release evidence comes from simulation, formal checks, and the physical and FPGA build flows. Board interoperability, silicon measurements, and full SDF replay remain open. A BITSYNC edge case affects the maximum stuffing count. [Verification scope and limits](docs/guides/verification.md#limits).

## A small demo

In this model simulation, a pin unit receives a UART frame. One lane shares the received token with the host and a second lane, which echoes the byte. You can see both the input and the echo in the capture. [Demo firmware](programs/uart_bridge_capture.trw) · [Reproduce the capture](docs/reports/demo/README.md)

![Simulated UART input and echo output with decoded bytes](docs/reports/demo/uart-multicast.png)

## Reproduce the release

### Compile firmware and check the model

Install the tools in the [environment setup](docs/DEVELOPMENT.md#environment),
then build and test the published source from a fresh checkout.

```sh
git clone --branch v1.0 --depth 1 https://github.com/Kanishk234/protocol-emulator-asic.git
cd protocol-emulator-asic
scripts/setup_venv.sh
source .venv/bin/activate
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw -o build/uart.json -r build/uart-report.md
python -m pytest -q tools/kernels/tests/test_uart.py -k uart_rx
```

The compiler writes the firmware image and a resource report. The three
receive tests check byte data and framing status in the model. Use the
[firmware recipes](programs/RECIPES.md) to compile a program or try the
SPI flash and I²C memory examples in simulation.

For a top-port RTL check, run
`make -C test COCOTB_TEST_FILTER='test_uart$'`. This test loads
firmware over host SPI and checks UART output at three baud rates.
`make -C test` also runs the SPI and I²C controller tests.
If a local sigrok installation returns an empty decode, see the
[decoder setup](docs/DEVELOPMENT.md#decoder-setup).

### Full regression and ASIC evidence

With the full tool setup and venv active, run `scripts/check_all.sh`.
A successful run ends with `check_all: PASS`. The first run downloads
PDK libraries and protocol captures. One independent run took about
59 minutes and produced a 12 GB waveform.
[Independent reproduction](docs/reports/PHASE6_RELEASE_CANDIDATE.md#independent-reproduction)

To exercise the released hardware netlist, download the release artifacts
and use the [gate-level replay instructions](docs/DEVELOPMENT.md#gate-level-simulation)
with their pinned PDK. The [release qualification](docs/reports/PHASE6_RELEASE_CANDIDATE.md)
identifies the official hardening run and the artifacts used for signoff.

## Explore the project

[Documentation](docs/README.md) ·
[Firmware examples](programs/README.md) ·
[RTL source map](docs/guides/rtl.md) ·
[Development and tests](docs/DEVELOPMENT.md) ·
[FPGA build](fpga/README.md)

Kanishk and Krithik developed TRIPWIRE using the [Tiny Tapeout IHP Verilog template](https://github.com/TinyTapeout/ttihp-verilog-template). See [LICENSE](LICENSE), [SRAM provenance](macro/RM_IHPSG13_1P_512x16_c2_bm_bist/PROVENANCE.json), and [verification dependencies](test_internal/vendor/) for third-party terms.
