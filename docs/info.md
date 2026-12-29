## How it works

TRIPWIRE emulates digital devices by loading firmware. Two lanes react to
events and run longer routines in SRAM. Four pin units handle sampling and
output timing, and a channel fabric can deliver one message to multiple
consumers. A host loads the program and configuration over SPI.

The qualified design uses 8×4 IHP CMOS5L tiles, 512×16 SRAM and a 50 MHz
internal clock. The v1.2 ASIC build passed hardening, precheck, top-port
gate-level tests and the layout viewer. Protocol results come from
digital simulation. The design also runs on an FPGA board. Silicon measurements remain open.

## How to test

1. Apply the clock and hold synchronous active-low `rst_n` low for several clock
   cycles. Release reset with host CS_n inactive/high.
2. Connect host CS_n to `ui[4]`, SCK to `ui[5]`, MOSI to `ui[6]` and MISO to
   `uo[3]`. Read at 5 MHz or less, and keep CS_n low for the whole transfer. `uo[6]` is IRQ. Firmware assigns the other 19 digital pads through
   owner registers.
3. Before every load after the first, clear the chip or pulse `rst_n` low again.
   The clear is a short list of host writes (`clear_sequence` in `tools/host`),
   and the host library sends it by itself. While the lanes are halted, load the compiled firmware, SRAM data, pin
   configuration and channel bindings. Then start the selected lanes. Reload
   after power loss or design deselection. Shared SRAM/config writes require
   all lanes halted.
4. Connect protocol pins according to the chosen program. The required components
   and signal roles depend on that program.

The repository's development guide explains how to compile examples and run the
simulations. The host library constructs load sequences. A board host supplies
SPI transport. The `test/` directory checks UART TX, SPI controller and I2C
controller through top-level ports in both RTL and official gate-level jobs.
The wider suite and exact scope are listed in `docs/PROTOCOL_SUPPORT.md`.

## Minimal UART example

Compile `programs/uart.trw` with `tripc` at the desired baud rate.
The default program has TX on `uo[0]` and RX on `ui[0]`.
Load the image while halted with `tools/host`, then enable its lane.
Write a DATA token containing a byte to HOST_IN to send an 8N1 frame.
With TX looped back to RX, read HOST_OUT to check the received byte.
See [the development guide](https://github.com/Kanishk234/protocol-emulator-asic/blob/main/docs/DEVELOPMENT.md) for the compiler invocation
and simulation steps.

## External hardware

A digital host is required to load programs, normally the demo-board
microcontroller. I2C needs external pull-ups. Other buses may need transceivers
or voltage translation suitable for the board and attached device. The chip
provides digital I/O; internal timing closure does not characterize external
pad, board or analog bus behavior.

## Physical verification policy

The qualified SRAM integration uses the complete merged GDS for CMOS5L KLayout
DRC, with zero violations required. D-185 excludes unsupported SRAM Magic DRC
and abstract-overlap fatality. D-196 supplies the geometry-checked derived SRAM
abstract used by the current flow. Vendor GDS and power-pin locations are
preserved. LVS, timing, electrical, antenna and routing checks remain required.
The current run reports zero raw overlaps, which does not mean full Magic DRC
was run. See `docs/BASELINE.md` for measured results and source-bound receipts.
