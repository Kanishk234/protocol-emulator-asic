# TRIPWIRE

**A protocol chip where 24 rules watch at once and nothing polls.** Load a new program and it speaks a
different protocol.

Two lanes each hold 12 "when this, do that" rules. A lane tests all 12 on every clock and carries out one that is
ready. Four pin units handle bit timing. Slower work runs as ordinary programs from the SRAM, and the rules keep
watching meanwhile.

## See it work

One chip, a different program each time. The videos show version 1.1. Its design was frozen on December 23, and the four
programs marked **new** were written after that. This page is about version 1.2, which fixes the faults that we found in 1.1 and
passes [our full check on the same board](fpga/pynq-z2/RESULTS.md#the-v12-chip). We have not connected the devices in the videos to it yet.

| [![Video: a page and a laptop show the same volume](docs/img/demos/three.jpg)](https://drive.google.com/file/d/1sJ45oYOdqXnyx4N2u_3jY6vKMwnhHehA/view) | [![Video: a TV shows HELLO JUDGES](docs/img/demos/tv.jpg)](https://drive.google.com/file/d/1Lwn4wY9BabBZzjmr3WIqg6tbFB8hE29o/view) | [![Video: a page with buttons for the music](docs/img/demos/spi.jpg)](https://drive.google.com/file/d/1mDsQmb1ylKDRJP-g0LZD2W6DdTmCab7p/view) |
| --- | --- | --- |
| **Speaks three protocols at once** (new). A key comes in over UART. TRIPWIRE sets the volume in an audio chip over SPI, and a laptop reads it over I²C as the name of a monitor. | **Controls a TV** (new). It turns the TV off and on over HDMI-CEC and asks it questions. It also sends the words that a separate circuit draws. | **Changes the volume while music plays** (new). It speaks SPI and I²S to an audio chip at the same time. |
| [![Video: a laptop finds a monitor](docs/img/demos/monitor.jpg)](https://drive.google.com/file/d/1Pdlkvn2VYd4HAeKQOiE3znd-_1z_dJYg/view) | [![Video: a Linux login in a web page](docs/img/demos/terminal.jpg)](https://drive.google.com/file/d/1I4DulvAjCOLdKe0kBEF-2ElH46SMBmF3/view) | [![Video: headphones on the board](docs/img/demos/music.jpg)](https://drive.google.com/file/d/10e60Leg8xWyjL4DRUUUJGxRHEwuGMg8g/view) |
| **Pretends to be a monitor** (new). Windows finds a display called TRIPWIRE. Load another name, and it finds HELLO JUDGES. | **Carries a Linux login** over UART. Hold the chip in reset, and the terminal is dead. | **Plays music** in headphones, over I²C and I²S. |

**Your turn.** [Run UART and I²C together in the browser](https://tripwire-ide.netlify.app/?demo=together), and change the program.

In the videos TRIPWIRE runs on an FPGA board at 50 MHz, because the chip has not been made yet.
[How each demo works](writeup/6-demos.pdf) · [Every measurement](fpga/pynq-z2/RESULTS.md)

## Does it work?

| Question | Answer | Check it |
| --- | --- | --- |
| Can it learn a protocol that we did not plan for? | Yes. HDMI-CEC, the language of the TV above, came three days after version 1.1 was frozen. And of 16 protocols that public randomness then chose for us, 13 work in simulation, 1 works in part, and 2 do not fit because they need eight data lines at once. Version 1.2 only repairs faults and passes the same tests | [Rules and results](docs/reports/RANDOM_DRAW.md) |
| Can it be made? | Yes. The layout passes Tiny Tapeout's full flow, precheck and gate-level tests. Static timing finds no violation at 50 MHz at three corners, and the slowest path has 1.48 ns to spare | [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52488838736), [timing](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52474547861) |
| Is the layout the design that we tested? | **Proven.** Gates and Verilog agree at all 9,443 compared points | `scripts/formal_netlist_equivalence.py` |
| Does the Verilog follow its specification? | **Proven** for the lanes, channels, host link, pin units and the wiring between them, for any input. The [21 faults of version 1.1](docs/guides/verification.md#known-faults-of-version-11) are fixed, and we know of no others | [Claim by claim](docs/reports/VERIFICATION_CLOSEOUT.md), with commands |
| Does it match its model? | 1,200 random programs, 2.9 million clocks, no difference, after we corrected one mistake in the model and one in the test. No exceptions for known faults | [Report and command](docs/reports/RANDOM_LOCKSTEP.md#run-it) |
| Would we notice a mistake? | A computer planted 500 random faults. Tests and proofs noticed all 442 that can have an effect (for 12 of them the sign is a proof that does not go through any more). Before that, 3,000 others in earlier versions helped us to improve the proofs | [Report](docs/reports/PLANTED_FAULTS.md), `scripts/planted_faults.py` |
| Does it work with real devices? | Version 1.1 does, in the FPGA: with an audio chip, a TV and one laptop out of two. The TV ignored our volume keys. Version 1.2 has not been tried with them yet | [Results and limits](fpga/pynq-z2/RESULTS.md) |
| UART, SPI and I²C at once? | 2,256 of 2,256 rounds on the FPGA, every byte right in both directions, against AMD's blocks in the same FPGA, with SPI at 186 kHz (version 1.1; version 1.2 passes a shorter run of the same test). In simulation, SPI at 417 kHz and more without a pause loses bytes, and the chip's flag says so | [Report](docs/reports/THREE_AT_ONCE.md) |

There is no silicon yet. [What else we do not know](docs/guides/verification.md#limits) ·
[Every bug we found](docs/BUGS.md)

## How it works

Each rule is a *triggered instruction*: a condition and an action, not a step in a list. This one sends the bytes
of a UART:

```
slot: when I0 is DATA  do SHOR O0 <- I0, f=0x11, deq
```

- `when I0 is DATA`: a byte is waiting at input I0.
- `SHOR O0 <- I0, f=0x11`: shift it up by one place, so that a 0 comes in below it as the start bit. OR in register
  r1, which holds the stop bit. Send the result to output O0.
- `deq`: take the byte off the input.

A pin unit listens to O0 and puts the ten bits on the wire, lowest first, at the speed it was set to. The other lane
and the host could listen at the same time, and no instruction would be spent on copying.

On the RP2040's PIO, a state machine waits for one thing at a time, and its program handles every bit. Here all 12
rules of a lane watch at once, and in one step a rule can test what has arrived, calculate with it and pass on the
result. If several rules are ready, the one written first goes first. A rule marked *urgent* also goes ahead of a
routine.

<img src="docs/img/blocks.svg" width="100%" alt="Block diagram. The chip has 19 protocol pins, which are 5 inputs, 6 outputs and 8 two-way pins, and 5 host pins, plus clock and reset. Four pin units and the host exchange 18-bit tokens with two identical lanes over shared channels. In each lane a token reaches all 12 slots at once, priority select chooses one, and it controls the ALU, whose result goes back to the channels. The lanes and the host share one 512 by 16 SRAM.">

*The whole chip. Its pins are the small squares at the top, and heavy lines show the way in, through a lane and back out.
A byte arrives as a token, and all 12 rules of a lane see it in the same clock. The chosen one controls the ALU, which makes the answer. Filled
arrows carry data, hollow ones control, and a slash gives the number of bits. This is simplified. The
[microarchitecture chapter](writeup/3-microarchitecture.pdf) has the full data path.*

| | |
| --- | --- |
| **Protocols** | UART, SPI and I²C from both ends. CAN, HDLC, SWD, JTAG, 1-Wire, SMBus, LIN, I²S and more, most of them in one direction or with a few frames. On the routed netlist, 146 recorded tests of programs and protocols give the same outputs, and 67 random programs too. [What each one covers](docs/guides/protocols.md) |
| **Two at once** | UART and I²C, [in your browser](https://tripwire-ide.netlify.app/?demo=together). Low-speed USB control transfers while the other lane echoes UART at 460,800 baud, [in simulation](docs/reports/LINK_DEMOS.md) |
| **Three at once** | UART, an SPI target and an I²C target on one chip, each sending and receiving, in simulation and [on an FPGA](docs/reports/THREE_AT_ONCE.md#on-the-fpga). [What was tested](docs/reports/THREE_AT_ONCE.md) |
| **Our own picks** | 10BASE-T frames with their CRC, PDM bit capture and a BiSS-C read, all written after version 1.1 was frozen, and low-speed USB, written before. They are demos in simulation. The Ethernet sender needs a 40 MHz clock. [USB and Ethernet limits](docs/reports/LINK_DEMOS.md) · [PDM and BiSS-C](docs/reports/FROZEN_RTL_CHALLENGE.md) |
| **Reaction** | Pin to pin in 7 clocks (140 ns), proven for an urgent rule at the top of its lane, whatever the other rules, routines and the host do, as long as nothing else writes to its output, for one change on a quiet pin. A change right at a clock edge can take one clock more |
| **Limits** | Four pin units, and an SPI controller needs three of them. One bit-sync engine, which CAN, HDLC, USB and receiving Ethernet need. SPI target at about 400 kHz. [What we do not know](docs/guides/verification.md#limits) |
| **Not done** | No silicon yet. Few real devices, and nothing wired to the pins of the board. With their real delays the gates ran only [seven short programs](docs/reports/GATE_DELAYS.md) |

[Write-up](writeup/README.md) ·
[How it differs from PIO and PRU](writeup/0-overview.pdf) ·
[How we used AI](docs/SUBMISSION.md#how-we-used-ai) ·
[Chip in 3D](https://kanishk234.github.io/protocol-emulator-asic/) ·
[v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) ·
[Datasheet](docs/info.md)

We built it for the Jane Street Protocol Emulator ASIC Competition, on 8×4 tiles in Tiny Tapeout's IHP
CMOS5L flow. The chip is 59% full, and the end of the [microarchitecture chapter](writeup/3-microarchitecture.pdf)
says why we stopped there.

![The layout, each cell colored by its block](writeup/source/layout.png)

## Try it

In a browser, open the [concurrent UART and I²C demo](https://tripwire-ide.netlify.app/?demo=together),
press Run and look at the pins. You can edit the firmware and the inputs. [IDE guide](tools/tripide/README.md)

From a checkout, with only Python 3.11 or newer:

```sh
PYTHONPATH=tools python3 -m tripide --replay docs/reviewer-kit/uart-i2c.json
```

It runs the same demo in the software model and prints `"passed": true`.

For the Verilog, follow the [environment setup](docs/DEVELOPMENT.md#environment) first. It needs Python 3.11 to 3.13.
The tests need Icarus Verilog 12: versions 13 and 14 reject the Verilog. Then, with the project venv active:

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
python -m pytest -q tools/kernels/tests/test_uart.py
make -C test COCOTB_TEST_FILTER='test_uart$'
```

Eight model tests and one RTL test should pass. The RTL test takes a minute or two. It loads the firmware over host SPI and
checks the UART output at three baud rates. Next, try the [SPI and I²C recipes](programs/RECIPES.md)
or the [full regression](docs/DEVELOPMENT.md#choose-the-right-check).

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
The way we connect the SRAM to the power grid comes from [Loom](https://github.com/thomasgilbert481/tt_um_loom),
another entry in this competition. We use its script, [src/pdn_cfg.tcl](src/pdn_cfg.tcl), under its Apache 2.0
license. Only a comment at the top was added.
Kanishk Sama, Krithik Sama, Aditya Patra and Anish Vivek developed the project. See [LICENSE](LICENSE),
[SRAM provenance](macro/RM_IHPSG13_1P_512x16_c2_bm_bist/PROVENANCE.json)
and [verification dependencies](test_internal/vendor/) for third-party terms.
