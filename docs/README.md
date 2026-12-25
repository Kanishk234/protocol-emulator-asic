# TRIPWIRE guide

Start with the [UART walkthrough](guides/architecture.md) to see how
a byte moves through the chip. Use the [setup guide](DEVELOPMENT.md)
to compile firmware and run your first test.

| If you want to… | Start here |
| --- | --- |
| Understand the whole design from the beginning | [Write-up](../writeup/README.md) |
| Review the competition submission | [Submission overview](SUBMISSION.md) and [reviewer kit](reviewer-kit/README.md) |
| Write a program or use the host interface | [Firmware tooling](guides/toolchain.md) and [protocol recipes](../programs/RECIPES.md) |
| Understand a hardware block | [RTL source map](guides/rtl.md) and the [architecture and ISA references](design/README.md) |
| Check what TRIPWIRE demonstrated | [Protocol results](guides/protocols.md) and [verification](guides/verification.md) |
| Inspect the ASIC or FPGA build | [Physical design](guides/physical-design.md) and [FPGA build](../fpga/README.md) |

The [datasheet](info.md) lists the pinout and host connections. The
[release evidence index](reports/README.md) links to qualification.
The [v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0)
links the latest hardware results.

[Contributing to TRIPWIRE](MAINTAINERS.md)
