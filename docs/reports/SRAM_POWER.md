# Estimated power while the SRAM is busy

**These are tool estimates, not silicon measurements.** On December 27 we simulated the routed netlist of the v1.1.0
release while programs read and wrote the SRAM, and OpenSTA worked out the power from the recorded activity. The chip
did not change.

- The whole chip takes about 10.7 mW at idle and 11.1 to 11.7 mW while our programs move data through the SRAM
  (typical corner, 1.20 V, 25 °C, 50 MHz).
- The SRAM itself takes 0.05 to 0.17 mW of that. When both lanes load and store without a pause it takes 0.53 mW.
- The flip-flops and the clock tree take 10.65 mW, 99% of the idle power, because all 2,436 flip-flops get a clock edge
  in every cycle. So energy per byte depends mostly on how fast the bytes move.

## Results

Typical corner. "Extra" is the active window minus a quiet window of the same loaded program.

| Workload | SRAM reads / writes | Clocks with an access | Flip-flops | Clock tree | Logic | SRAM | Chip | Extra |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Idle after reset | 0 / 0 | 0% | 6.500 | 4.153 | 0.058 | 0.015 | **10.73 mW** | |
| UART send, 1 Mbaud (never uses the SRAM) | 0 / 0 | 0% | 6.672 | 4.153 | 0.205 | 0.015 | **11.05 mW** | 0.06 |
| `spi_target_flash` read, 781 kHz | 246 / 0 | 1.7% | 6.680 | 4.153 | 0.201 | 0.048 | **11.08 mW** | 0.13 |
| `spi_capture`, 1.56 MHz | 192 / 48 | 1.9% | 6.667 | 4.153 | 0.187 | 0.051 | **11.06 mW** | 0.09 |
| `uart_rolling_capture`, 2.08 Mbaud | 468 / 62 | 6.8% | 6.669 | 4.153 | 0.244 | 0.098 | **11.16 mW** | 0.21 |
| `eth10_tx`, one frame | 474 / 0 | 14.3% | 6.689 | 4.153 | 0.493 | 0.170 | **11.51 mW** | 0.56 |
| `eth10_rx`, one frame | 288 / 72 | 12.3% | 6.719 | 4.153 | 0.695 | 0.157 | **11.72 mW** | 0.43 |
| Host writes 64 words | 0 / 64 | 0.8% | 6.534 | 4.153 | 0.138 | 0.039 | **10.86 mW** | 0.14 |
| Host reads 64 words | 66 / 0 | 0.8% | 6.532 | 4.153 | 0.126 | 0.030 | **10.84 mW** | 0.03 |
| Stress: both lanes load and store | 643 / 108 | 50.0% | 6.589 | 4.153 | 0.589 | 0.528 | **11.86 mW** | 1.08 |

A routine is itself stored in the SRAM, so each instruction is a read. That is why none of these programs is mostly
writes: at most one access in five is a write. Only the host can make pure writes. 50% is the most the two lanes can reach, because
each has one clock in four.

## Energy for each delivered byte

A delivered byte is a payload byte that reached its destination and that the test compared with what was sent.
Commands, addresses and host polling do not count, but their energy does.

| Workload | Delivered bytes | Whole chip | Extra over quiet | SRAM alone |
| --- | --- | --- | --- | --- |
| UART send, 1 Mbaud | 11 decoded on uo0 | 201 nJ/B | 1.16 nJ/B | 0.28 nJ/B, all of it waiting |
| `spi_target_flash` read | 24 read by the SPI controller | 133 nJ/B | 1.55 nJ/B | 0.58 nJ/B |
| `spi_capture` | 48 stored, then read back | 57.0 nJ/B | 0.46 nJ/B | 0.26 nJ/B |
| `uart_rolling_capture` | 32 stored, then read back | 54.3 nJ/B | 1.00 nJ/B | 0.48 nJ/B |
| `eth10_tx` | 72 on the wire, with preamble and FCS | 10.6 nJ/B | 0.51 nJ/B | 0.16 nJ/B |
| `eth10_rx` | 64 stored, FCS checked | 10.7 nJ/B | 0.40 nJ/B | 0.14 nJ/B |
| Host writes | 128 written, then read back | 14.3 nJ/B | 0.18 nJ/B | 0.05 nJ/B |
| Host reads | 128 read | 14.3 nJ/B | 0.04 nJ/B | 0.04 nJ/B |

`eth10_tx` runs at the bench's 50 MHz, so its line runs at 12.5 Mb/s instead of 10.

## How much the numbers move

| Assumption | Effect |
| --- | --- |
| Slow corner, 1.08 V, 125 °C | Idle 8.56 mW, stress 9.48 mW, `eth10_rx` 8.6 nJ/B |
| Fast corner, 1.32 V, -40 °C (SRAM library: -55 °C) | Idle 13.31 mW, stress 14.72 mW, `eth10_rx` 13.3 nJ/B |
| Real gate and wire delays, so glitches count | Idle +0.01, `eth10_tx` +0.26, `eth10_rx` +0.30, stress +0.42 mW. The tables above have none |
| The SRAM library's energies are 50% off | At most 0.09 mW for our programs, 0.26 mW for the stress |

## What the SRAM model covers

The library gives one energy for each access: 19.6 pJ for a read, 23.5 pJ for a write, 0.31 pJ for a clock without an
access (typical corner). It adds small energies when the address, data or control inputs change, and 0.1 µW of leakage.
The energy does not depend on the address, the data or how many output bits change, and the library gives the outputs
no energy of their own. The wires they drive are counted in the SRAM column.

Two corrections to what OpenSTA does by itself:

- It takes the SRAM's enable pins as independent, but WEN and REN are opposites here and a write needs MEN. We count
  the state of the pins at each clock instead. That adds up to 0.07 mW (stress) and 0.02 mW for our programs.
- It ignores the recorded activity of the SRAM's 16 outputs and the 56 buffers behind them. We give it a temporary copy
  of the library without the clock-to-output delay, which fixes that. It adds up to 0.014 mW.

## Checks

- Our [first estimates](https://github.com/Kanishk234/protocol-emulator-asic/tree/d43e328f9100359fd230dc3b3715c3a3fbfbc2ba/test_internal/phase1)
  came out the same: 10.8 mW idle and 11.0 mW for the UART. Those windows included the reset and the loading. These tables
  use only the marked windows.
- All 138,731 cell pins had a recorded activity in each run. Between 9,340 and 24,894 of them moved in the runs with traffic.
- Every workload checks its data. The SRAM's pins are read 1 ns before each clock edge.
- The delays for the glitch runs come from the release's SPEF. They have the same 89,529 paths and 94,679 wires as
  [the release's delay file](GATE_DELAYS.md), and the worst setup and hold slack match the release's `metrics.csv`.

- The release's wiring model (SPEF) is the one of [gds run 51429060071](phase3_host_out_official_green_51429060071.json) with
  another date in line 3: with the old date put back, its hash is the one recorded there. The netlist is the same too. So the
  [timing of the extracted layout](phase4_host_out_functional_timing_51461981663.json) from that run also describes v1.1.0.

## Limits

- One wiring model (nominal), one voltage for the whole chip, and no pads or board.
- Short windows: 20 to 290 µs, one data pattern each.
- The SDC is LibreLane's standard one with the values in the release's `resolved.json`. The release's own final SDC was
  not at hand.
- OpenSTA was built from source at the revision that LibreLane 3.1.0 uses (`e983e15b`, with LibreLane's two patches).

## Run it

Get `tt_um_tripwire.v` (SHA-256 `00f1e03f…`) and `tt_um_tripwire.nom.spef` (`3dc6946e…`) from the
[v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0). The cell models and Icarus 13
come from `scripts/gl_local.sh` with `PDK_REV=e73adb4045731ddec21634146d536380057f6a26`. For the slow and fast corners, add
those two cell libraries from the same PDK revision.

```sh
python test_internal/power/run_power.py --netlist tt_um_tripwire.v --spef tt_um_tripwire.nom.spef \
  --pdk-root PDK --icarus ICARUS13 --sta sta --out build/power --corners typ,slow,fast \
  reset_idle uart_send spi_memory_read spi_capture uart_ring ethernet_send ethernet_receive host_write host_read memory_stress
```

This takes about 10 minutes on four cores. `--delays LIST` adds the layout's delays, with a list made by
`test_internal/gl_timing/sdf_to_list.py`. [All numbers](sram_power_v1.1.0.json)
