# TRIPWIRE

**A protocol chip where 24 rules watch at once and nothing polls.** Load new rules and it speaks a
different protocol.

Two lanes each hold 12 "when this, do that" rules and test all of them on every clock. Four pin units
handle bit timing. One message can reach several readers without an instruction. Slower work runs as
routines from SRAM underneath, and the rules keep watching.

<img src="docs/img/blocks.svg" width="100%" alt="Block diagram. The chip has 19 protocol pins, which are 5 inputs, 6 outputs and 8 two-way pins, and 5 host pins, plus clock and reset. Four pin units and the host exchange 18-bit tokens with two identical lanes over shared channels. In each lane a token reaches all 12 slots at once, priority select chooses one, and it controls the ALU, whose result goes back to the channels. The lanes and the host share one 512 by 16 SRAM.">

*The whole chip. Its pins are the small squares at the top, and heavy lines show the way in, through a lane and back out.
A byte arrives as a token, and all 12 rules of a lane see it in the same clock. The chosen one controls the ALU, which makes the answer. Filled
arrows carry data, hollow ones control, and a slash gives the number of bits. This is simplified. The
[microarchitecture chapter](writeup/3-microarchitecture.pdf) has the full data path.*

| | |
| --- | --- |
| **Protocols** | UART, SPI and I²C from both ends, CAN, HDLC, SWD, JTAG, 1-Wire, SMBus, LIN, I²S and more. 50 protocol cases pass on the routed netlist. [What each one covers](docs/guides/protocols.md) |
| **Two at once** | UART and I²C, [in your browser](https://tripwire-ide.netlify.app/?demo=together). Low-speed USB control transfers while the other lane echoes UART at 460,800 baud, [in simulation](docs/reports/LINK_DEMOS.md) |
| **Added after the freeze** | Low-speed USB, a 10BASE-T frame demo, PDM bit capture and a BiSS-C read. Only firmware changed. [USB and Ethernet limits](docs/reports/LINK_DEMOS.md) · [PDM and BiSS-C](docs/reports/FROZEN_RTL_CHALLENGE.md) |
| **Picked by chance** | Public randomness chose 16 more protocols for the frozen chip: 12 work, 2 work in part, 2 need more wires than it has. [Rules and results](docs/reports/RANDOM_DRAW.md) |
| **Reaction** | Pin to pin in 7 clocks (140 ns), proven for a rule that is loaded alone |
| **Checked by** | Tests in two simulators, [random programs against a model](docs/reports/RANDOM_LOCKSTEP.md), [proofs of the parts](writeup/5-verification.pdf), and an [FPGA at 50 MHz](fpga/pynq-z2/RESULTS.md) |
| **Not done** | No silicon yet. No real device on the other end yet. No gate-level simulation with full delays |

[Write-up](writeup/README.md) ·
[How it differs from PIO and PRU](writeup/0-overview.pdf) ·
[How we used AI](docs/SUBMISSION.md#how-we-used-ai) ·
[Chip in 3D](https://kanishk234.github.io/protocol-emulator-asic/) ·
[v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) ·
[Datasheet](docs/info.md)

We built it for the Jane Street Protocol Emulator ASIC Competition. It fills 8×4 tiles in Tiny Tapeout's
IHP CMOS5L flow.

![The submitted layout, each cell colored by its block](writeup/source/layout.png)

## Try it

In a browser, open the [concurrent UART and I²C demo](https://tripwire-ide.netlify.app/?demo=together),
press Run and look at the pins. You can edit the firmware and the inputs. [IDE guide](tools/tripide/README.md)

From a checkout, with only Python 3.11 or newer:

```sh
PYTHONPATH=tools python3 -m tripide --replay docs/reviewer-kit/uart-i2c.json
```

It runs the same demo in the software model and prints `"passed": true`.

For the Verilog, follow the [environment setup](docs/DEVELOPMENT.md#environment) first. Then, with the
project venv active:

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
python -m pytest -q tools/kernels/tests/test_uart.py
make -C test COCOTB_TEST_FILTER='test_uart$'
```

Eight model tests and one RTL test should pass. The RTL test loads the firmware over host SPI and
checks the UART output at three baud rates. Next, try the [SPI and I²C recipes](programs/RECIPES.md)
or the [full regression](docs/DEVELOPMENT.md#choose-the-right-check).

## What passed

| Evidence | Result |
| --- | --- |
| Released ASIC | Hardening at 50 MHz, precheck, gate-level tests and viewer all passed on the v1.1.0 tag itself. [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934) |
| Protocols on the gates | 22 + 28 protocol cases passed on that same netlist, without delays. [First receipt](docs/reports/phase3_host_out_protocol_replay_51461985884.json) · [Second receipt](docs/reports/phase3_host_out_showcase_replay_51461990642.json) |
| Chip against model | 560 random programs agree on every clock, after we fixed the model and listed the chip's faults. In a second set with only bit-sync settings, 2 of 490 still differ. [Report](docs/reports/RANDOM_LOCKSTEP.md) |
| FPGA board | A PYNQ-Z2 at 50 MHz matched 146 recorded RTL cases and ran UART and I²C at once, with test partners inside the FPGA. [Results and limits](fpga/pynq-z2/RESULTS.md) |

[Verification limits](docs/guides/verification.md#limits) · [Known bugs](docs/BUGS.md)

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
