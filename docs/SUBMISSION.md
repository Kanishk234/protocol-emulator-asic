# TRIPWIRE submission overview

TRIPWIRE is a firmware-programmable protocol emulator for Tiny Tapeout
IHP CMOS5L. Timed pin units handle the wire, triggered instructions in
two lanes act on arriving tokens, and short SRAM routines handle longer
sequences. The multicast fabric lets a lane send one result to a pin
unit and the host. Loading a new program changes the protocol without
changing the hardware.

[Released source and downloads](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) ·
[Browser IDE](https://tripwire-ide.netlify.app/) ·
[Chip layout](https://kanishk234.github.io/protocol-emulator-asic/) ·
[Datasheet](info.md)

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
| ASIC qualification | The design uses 8×4 tiles and a 50 MHz clock. Tiny Tapeout GDS, precheck, gate-level tests, and viewer passed in run 51429060071. All 36 physical input hashes in its receipt match the release tag. [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51429060071) · [Hash receipt](reports/phase3_host_out_official_green_51429060071.json) |
| Protocol verification | Top-port gate-level checks cover UART TX, SPI controller, and I²C controller. The protocol matrix gives roles, speeds, and scope for the broader tests. [Protocol matrix](guides/protocols.md) |
| Earlier model and formal campaigns | The freeze campaign compared 100 million RTL and model clocks. Formal results cover specific scheduling, isolation, and protocol properties with stated premises and bounds. [Verification report](reports/VERIFICATION_REPORT.md) · [Limits](guides/verification.md#limits) |
| PYNQ-Z2 at 50 MHz | The board matched 146 recorded RTL cases over about 51 million clocks. Separate on-FPGA peers exercised UART, SPI, I²C, and concurrent UART with I²C. The board used internal wiring and FPGA memory. [Results, source provenance, and replay instructions](../fpga/pynq-z2/RESULTS.md) |

The HOST_OUT poll bug illustrates how the checks work together. A host
read could consume a token that it reported as absent. The FPGA
720-byte sweep loses one byte with the old logic and zero after the
fix. The recording with the old behavior still differs when replayed
against the fix, which checks that replay detects the change.
[Bug and verification review](reports/DATA_LOSS_MAIN_REVIEW_20261222.md) ·
[Board results](../fpga/pynq-z2/RESULTS.md)

## Reproduce a check

From the repository root with the [project venv](DEVELOPMENT.md#environment)
active, run the targeted IDE test. It uses the editable firmware and
independent software peers and checks payloads, I²C completion, and
wire overlap.

```sh
python -m pytest -q tools/tripide/test_experiments.py -k concurrent
```

For hardware verification, run the [top-port tests](../test/README.md)
or follow the [PYNQ-Z2 bring-up](../fpga/pynq-z2/README.md). For a new
program, start with the [architecture walkthrough](guides/architecture.md),
[ISA](design/ISA.md), and [toolchain guide](guides/toolchain.md).

We used AI coding assistants for implementation, tests, documentation,
and verification tooling. The evidence links identify which tools
actually ran and which source revisions they checked. External-device
interoperability, silicon measurements, and full SDF replay remain open.
