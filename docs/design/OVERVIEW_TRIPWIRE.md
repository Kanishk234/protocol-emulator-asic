# TRIPWIRE overview

TRIPWIRE loads firmware over host SPI. That firmware decides how the
chip responds to a digital bus. The same design can transmit UART
frames, drive an SPI transaction, or answer I²C requests as a small
memory device.

## How it works

Pin units sample and drive signals on a configured schedule. They
exchange tokens with two programmable lanes through a multicast
fabric. A lane keeps a small set of instructions ready to react to
incoming tokens. Longer work, such as fetching a byte from an emulated
memory, uses routines in the shared 512×16 SRAM.

This division gives the pin units control of signal timing while the
lanes decide how to handle each event. Contention for channel outputs
or SRAM still matters to firmware. The verified timing bounds state
their entry and service assumptions.

[Walk through a UART byte](../guides/architecture.md) · [Architecture contract](ARCHITECTURE.md) · [Instruction set](ISA.md)

## Current status and limits

The published v1.1 design occupies 8×4 IHP CMOS5L tiles and has a
20 ns internal clock constraint. The official GDS, precheck,
gate-level tests and viewer passed in its [official ASIC run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189).
Version 1.0 also met the 50 MHz constraint in a Basys 3 build.

The [protocol matrix](../guides/protocols.md) describes the demonstrated
firmware and test conditions. The [verification guide](../guides/verification.md)
records the limits of the SDF replay and the BITSYNC edge case that
version 1.1 corrects.
Version 1.1 also [runs on a PYNQ-Z2 board](../../fpga/pynq-z2/RESULTS.md). Silicon results remain open.

[v1.0 qualification and artifact hashes](../reports/PHASE6_RELEASE_CANDIDATE.md)

## Historical planning

Early area estimates, alternative lane counts and schedule assumptions
are in the [historical overview](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/design/OVERVIEW_TRIPWIRE.md).
The [maintainer index](../MAINTAINERS.md) links to current checklists
and decision records.
