# TRIPWIRE submission overview

TRIPWIRE is a firmware-programmable protocol emulator for Tiny Tapeout
IHP CMOS5L. Timed pin units handle the wire, triggered instructions in
two lanes act on arriving tokens, and short SRAM routines handle longer
sequences. The multicast fabric lets a lane send one result to a pin
unit and the host. Loading a new program changes the protocol without
changing the hardware.

[Released source and downloads](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) ·
[Write-up](../writeup/README.md) ·
[Reviewer kit](reviewer-kit/README.md) ·
[Browser IDE](https://tripwire-ide.netlify.app/) ·
[Chip layout](https://kanishk234.github.io/protocol-emulator-asic/) ·
[Datasheet](info.md)

TRIPWIRE was made by Kanishk Sama, Krithik Sama, Aditya Patra and Anish Vivek.

## Watch it work

The chip's design has not changed since December 23, 2026. The programs of the first four demos were written after that. In all
six TRIPWIRE runs on an FPGA board at 50 MHz, because the chip has not been made yet.

| Video | Protocols |
| --- | --- |
| [It speaks three protocols at once](https://drive.google.com/file/d/1sJ45oYOdqXnyx4N2u_3jY6vKMwnhHehA/view): a key comes in, the volume of an audio chip changes, and a laptop reads it as the name of a monitor | UART, SPI and I²C at the same time |
| [It turns a TV off and on](https://drive.google.com/file/d/1Lwn4wY9BabBZzjmr3WIqg6tbFB8hE29o/view), and sends the words that a separate circuit draws | HDMI-CEC, UART |
| [It changes the volume while music plays](https://drive.google.com/file/d/1mDsQmb1ylKDRJP-g0LZD2W6DdTmCab7p/view) | SPI and I²S at the same time |
| [A laptop finds a monitor called TRIPWIRE](https://drive.google.com/file/d/1Pdlkvn2VYd4HAeKQOiE3znd-_1z_dJYg/view) | I²C, as the target |
| [It carries a Linux login](https://drive.google.com/file/d/1I4DulvAjCOLdKe0kBEF-2ElH46SMBmF3/view) | UART |
| [It plays music in headphones](https://drive.google.com/file/d/10e60Leg8xWyjL4DRUUUJGxRHEwuGMg8g/view) | I²C, then I²S |

[How each demo works, and what it does not show](../writeup/6-demos.pdf) · [Every measurement](../fpga/pynq-z2/RESULTS.md)

## See two protocols run together

Open [UART + I²C together](https://tripwire-ide.netlify.app/?demo=together). UART sends
`TRIPWIRE` and receives `tripwire` on one lane while the other drives a
reference I²C target. The I²C controller sends writes, issues a repeated
START, and returns the target's three reply bytes to the host. The
check measures whether UART input and output edges occur inside one I²C
START-to-STOP window, so sequential exchanges would fail.

Change the I²C period from 130 to 250 model clocks and run again. The
I²C clock slows while UART stays at 115200 baud. The IDE runs the
digital model in the browser. The PYNQ-Z2 evidence uses the same
combined firmware with a longer workload and on-FPGA peers.

The browser IDE also runs the standalone UART, SPI, and I²C examples.
To try the showcase from this checkout, launch the
[local IDE](../tools/tripide/README.md) and open
`http://127.0.0.1:8765/?demo=together`.
[Combined replay test](../test_internal/fpga/replay/test_together.py) ·
[PYNQ-Z2 results](../fpga/pynq-z2/RESULTS.md)

## Evidence for the release

The hardware release is **v1.1.0**, commit
`a04661389a8c6cf2ca8123534ca801d7d2bfed6d`. The browser IDE and this
write-up are developed on `main`.

| What | What was verified |
| --- | --- |
| ASIC qualification | The design uses 8×4 tiles and a 50 MHz clock. GDS, precheck, gate-level tests, and viewer passed on the v1.1.0 tag. The repository audit passed on it too. [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934) · [Release-commit audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51488837956) |
| Protocol verification | The official gate-level checks cover UART TX, SPI controller, and I²C controller. 50 more protocol cases pass on the same netlist, without delays. The protocol matrix gives roles, speeds, and scope for the broader tests. [Protocol matrix](guides/protocols.md) |
| Chip against model | 1,930 random programs agree on every clock, after we fixed the model and told it about the chip's known faults. [Report](reports/RANDOM_LOCKSTEP.md) |
| Chip against its specification | Proven for the lanes, the channels, the host link, the pin units, the wiring between them and the 7-clock reaction. The released gates are proven to be the same design as the Verilog. [Claim by claim](reports/VERIFICATION_CLOSEOUT.md) |
| Would we notice a mistake? | A computer planted 2,000 random faults in the Verilog. Tests and proofs noticed all 1,823 that can have an effect, and all 450 in a second draw of 500. [Report](reports/PLANTED_FAULTS.md) |
| Protocols picked by chance | After the hardware was frozen we published lists of protocols that we had no program for, and public randomness chose 16. In simulation 13 work, 1 works with half of its data lines, and 2 do not fit because they need eight data lines at once. [Lists, rules and results](reports/RANDOM_DRAW.md) |
| Formal | Scheduling, isolation, and protocol properties of parts of the design, with stated premises and bounds. [Verification report](reports/VERIFICATION_REPORT.md) · [Limits](guides/verification.md#limits) |
| PYNQ-Z2 at 50 MHz | The board matched 146 recorded RTL cases over about 51 million clocks. Separate on-FPGA peers exercised UART, SPI, I²C, and concurrent UART with I²C. The board used internal wiring and FPGA memory. [Results, source provenance, and replay instructions](../fpga/pynq-z2/RESULTS.md) |

The HOST_OUT poll bug illustrates how the checks work together. A host
read could consume a token that it reported as absent. The FPGA
720-byte sweep loses one byte with the old logic and zero after the
fix. The recording with the old behavior still differs when replayed
against the fix, which checks that replay detects the change.
[Bug and verification review](reports/DATA_LOSS_MAIN_REVIEW_20261222.md) ·
[Board results](../fpga/pynq-z2/RESULTS.md)

## Reproduce a check

The [frozen-RTL challenge](reports/FROZEN_RTL_CHALLENGE.md) adds PDM
microphone capture and a BiSS-C position reader using firmware on the
v1.1.0 design. The test loads both programs over host SPI and checks
their wire behavior and host replies.
[Replay on the submitted gate-level netlist](reviewer-kit/README.md#replay-the-new-firmware-on-the-submitted-netlist)

The [reviewer kit](reviewer-kit/README.md) includes two saved sessions
and a walkthrough of the DHT11 target program added after v1.0. With the
[project venv](DEVELOPMENT.md#environment) active, replay the same
editable session used for the concurrent showcase.

```sh
PYTHONPATH=tools python -m tripide --replay docs/reviewer-kit/uart-i2c.json
```

For hardware verification, run the [top-port tests](../test/README.md)
or follow the [PYNQ-Z2 bring-up](../fpga/pynq-z2/README.md). For a new
program, start with the [architecture walkthrough](guides/architecture.md),
[ISA](design/ISA.md), and [toolchain guide](guides/toolchain.md).

## How we used AI

We used Claude and Codex for Verilog, firmware, tests, proofs, tools and
documentation. Team members decided on changes to the specification,
hardware and layout settings. [Decision log](DECISIONS.md)

Work on the model was not to read the Verilog, and the reverse. The same
kind of assistant worked on both, so they can share a misreading of the
specification. We therefore also check with sigrok, recordings of real
devices and an I²C controller that we did not write. The last part of the
[verification chapter](../writeup/5-verification.pdf) says what still got through.

## Open

There is no silicon to measure yet. Three kinds of real device were tried, all on the FPGA: an audio chip, two laptops and a TV. The gates ran with
their real delays for [six short programs](reports/GATE_DELAYS.md) only.
