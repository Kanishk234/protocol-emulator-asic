# TRIPWIRE

Load one program and TRIPWIRE echoes a UART byte while sending a copy
to the host. Load another and the same chip answers I²C reads from
its own SRAM. We built it for the Jane Street Protocol Emulator ASIC
Competition using Tiny Tapeout's IHP CMOS5L flow.

**New here? Start with the [write-up](writeup/README.md)**, six short documents on the architecture, ISA,
microarchitecture, toolchain and verification.

[Download v1.1.0](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) ·
[Submission overview](docs/SUBMISSION.md) ·
[Reviewer kit](docs/reviewer-kit/README.md) ·
[View the chip layout](https://kanishk234.github.io/protocol-emulator-asic/) ·
[Try TRIPWIRE IDE](https://tripwire-ide.netlify.app/) ·
[Read the datasheet](docs/info.md)

![Simulated UART input and echo output with decoded bytes](docs/reports/demo/uart-multicast.png)

In this simulation, a pin unit samples a UART frame and hands it to a
lane. The lane publishes the result on a channel shared by the host and
a second lane. The host can record framing errors, and the second lane
echoes valid bytes. [Firmware](programs/uart_bridge_capture.trw) ·
[Capture and test instructions](docs/reports/demo/README.md)

## How it works

A pin unit samples or drives the wire on a programmed schedule.
The two programmable lanes respond to messages called tokens. Each
lane holds twelve short instructions that can fire when their input
and output conditions are ready. The lane doesn't fetch an instruction
on that reaction path. Longer operations, such as fetching the next
byte for an I²C read, run as routines in the shared 512×16 SRAM.

The same pin units, lanes and channels handle all of the examples.
The [architecture walkthrough](docs/guides/architecture.md) explains
where timing, pin direction and buffering come from.

## Try it

Run UART and I²C at the same time in the browser, or try the individual
UART, SPI, and I²C examples. You can edit the firmware, change the inputs,
and inspect the pin trace. [Run the concurrent demo](https://tripwire-ide.netlify.app/?demo=together) ·
[IDE guide](tools/tripide/README.md)

Follow the [environment setup](docs/DEVELOPMENT.md#environment), then
run this from the repository root with the project venv active.

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
python -m pytest -q tools/kernels/tests/test_uart.py
make -C test COCOTB_TEST_FILTER='test_uart$'
```

Expect eight model tests and one top-port RTL test to pass. The RTL
test loads the firmware over host SPI and checks UART output at
three baud rates. Try the [SPI and I²C recipes](programs/RECIPES.md)
next, or see the [full regression instructions](docs/DEVELOPMENT.md#choose-the-right-check).

## What passed

| Evidence | Result |
| --- | --- |
| Released ASIC | The 50 MHz design fits 8×4 Tiny Tapeout tiles. Official hardening, precheck, gate-level tests and viewer passed on the physical inputs used by v1.1.0. [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189) · [Release-commit audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51488837956) |
| Protocol behavior | UART TX, SPI controller and I²C controller passed the official top-port gate-level tests. The [protocol matrix](docs/guides/protocols.md) lists the broader scenarios with their exact scope. |
| Model agreement | The earlier freeze campaign compared 100 million model and RTL clocks with zero differences. [Verification report](docs/reports/VERIFICATION_REPORT.md) |
| FPGA board | The 50 MHz PYNQ-Z2 run matched 146 recorded RTL cases and exercised concurrent UART and I²C with on-FPGA partners. [Board results and limits](fpga/pynq-z2/RESULTS.md) |

External-device interoperability, silicon measurements, and full SDF
replay remain open. [Verification limits](docs/guides/verification.md#limits)

## Where things live

| Folder | Contents |
| --- | --- |
| [src/](src), [macro/](macro) | Verilog and ASIC macro inputs |
| [spec/](spec), [docs/design/](docs/design) | Encoding definitions and hardware contract |
| [tools/](tools) | Compiler, simulator, host library and reference protocol peers |
| [programs/](programs) | Firmware source and runnable examples |
| [test/](test), [test_internal/](test_internal), [formal/](formal) | Top-port tests, internal simulations, coverage and formal checks |
| [fpga/](fpga) | FPGA board build files |
| [docs/](docs) | Reader guides, datasheet and release evidence |

TRIPWIRE uses the [Tiny Tapeout IHP Verilog template](https://github.com/TinyTapeout/ttihp-verilog-template).
Kanishk Sama, Krithik Sama, Aditya Patra and Anish Vivek developed the project. See [LICENSE](LICENSE),
[SRAM provenance](macro/RM_IHPSG13_1P_512x16_c2_bm_bist/PROVENANCE.json)
and [verification dependencies](test_internal/vendor/) for third-party terms.
