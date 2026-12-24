# Recordings for the finished chip

146 passing simulations of the v1.1 RTL (`cfcc3a00`), saved as pin values on every
clock. All of them matched on the FPGA. They can be used to check the real chip.

This is a plan. It has not been tried on a chip.

## Format

Each `.rpl.gz` file is gzip-compressed little-endian 64-bit words:

| Bits | Meaning |
| --- | --- |
| 7:0 | `ui_in` |
| 15:8 | `uio_in` |
| 23:16 | `uo_out` |
| 31:24 | `uio_out` |
| 39:32 | `uio_oe` |
| 40 | `rst_n` |
| 41 | Compare the outputs |
| 42 | Last word |
| 63:43 | Number of clocks these values last |

Inputs are the values the chip samples at a rising clock edge. Outputs are the
values just before that edge. `tools/host/replay.py` reads the files.

## Order of tests

1. Read the chip ID over the host port: `0x0102`, `0x7157`.
2. Play `chip.identity_time_sram`, then the other `chip.*` recordings.
3. Play `host_poll.byte_at_every_clock_of_a_poll`. It checks the v1.1 fix. A chip
   without the fix differs on `uo3`.
4. Play the rest.
5. Load firmware live and connect real devices. See
   `docs/design/phases/PHASE7_HARDWARE_VALIDATION.md`.

## What the tester needs

- It must drive 16 inputs, `rst_n` and the clock, and sample the outputs once per
  clock. The recordings count clocks, so a slower clock can be used as a first step.
  Slow playback does not test the chip at 50 MHz.
- `uio_oe` is not visible on the package. On a `uio` pin with `uio_oe` 0, the tester
  drives `uio_in`. With `uio_oe` 1, it must release the pin and compare `uio_out`.
- Change inputs well away from the rising clock edge.
- Look at the first difference only. Later ones can follow from it.
