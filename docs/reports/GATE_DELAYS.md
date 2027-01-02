# The routed gates with their real delays

On December 26 we ran protocol tests on the netlist of the v1.1.0 release with the delays that the tools calculated from the
finished layout (SDF). The netlist is unchanged. This closes the item that
[PHASE5_SDF_REPLAY.md](PHASE5_SDF_REPLAY.md) left open.

## Results

| Test | Slow, 1.08 V, 125 °C | Typical, 1.20 V, 25 °C | Fast, 1.32 V, -40 °C |
| --- | --- | --- | --- |
| UART send (`test/test.py`) | pass | pass | pass |
| SPI controller (`test/test.py`) | pass | pass | pass |
| I²C controller (`test/test.py`) | pass | pass | pass |
| CAN frame with acknowledge (`test_l3`) | pass | not run | pass |
| SWD read with a wait and retry (`test_l3`) | pass | not run | not run |
| JTAG ID code (`test_l3`) | pass | not run | not run |

Each test loads its program through the host pins at 50 MHz.

## The v1.2 chip

On December 29 we ran the same tests on the netlist of step 5 of [the plan for v1.2](../design/V1_2_PLAN.md) (source `63d29c70`,
[layout](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845945)), with the delays of its own layout. The same 13 runs pass:
UART, SPI and I²C at three corners, CAN at the slow and the fast one, SWD and JTAG at the slow one. One is new, also at the slow corner:
an HDLC receiver that starts while the other side already sends flags (`test_hdlc_fill`), which v1.1.0 cannot do. It passes too.

The simulator set 91,227 cell paths and added 96,634 wire delays. No path was missing. The largest piece of wire that was left out has 0.012 ns.

### USB, Ethernet receive and `uart_spi_i2c` (Issue #63, public CI)

On January 2, 2027 we ran the three hardest targets publicly in `.github/workflows/issue63-gl-timing.yaml`
([run `53239457687`](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/53239457687)) against the
latest merged `v1.2-asic` layout ([run `52488838736`](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52488838736),
source `5774e1fa`). `git diff --quiet "$GDS_SHA" HEAD -- src/ macro/ info.yaml config.json` passed, and
`tt_um_tripwire.v` has the exact same SHA-256 (`97070c7a...`) as step 5 above. All 6 matrix jobs passed (10/10 cocotb
cases) with `path_delays: 104327 cells, 91227 lines, 148482 paths set, 0 lines without a path` and `sigrok-cli 0.7.2`
installed for `test_all_three_400k`:

| Test | Slow, 1.08 V, 125 °C | Fast, 1.32 V, -40 °C | Measured result |
| --- | --- | --- | --- |
| `usb_ls_keyboard` (`test_usb_keyboard:pc_reads_typed_keys`) | pass (1/1, `727.72s` real / `7.10 ms` sim / `13m20s` job) | pass (1/1, `651.75s` real / `7.10 ms` sim / `12m29s` job) | Max turnaround `6.12` bit times over `51` replies (limit `7.5`) |
| Ethernet RX (`test_ethernet_demo:receive_with_crc`, jitter `0/3/5 ns`, missing `2/12/22`) | pass (3/3, `1379.99s` real / `11.27 ms` sim / `24m25s` job) | pass (3/3, `1251.87s` real / `11.27 ms` sim / `22m5s` job) | Valid CRC-32 frames received across all 3 jitter/preamble cases (damage-rejection test not run here) |
| `uart_spi_i2c` (`test_all_three:test_all_three_400k`) | pass (1/1, `135.33s` real / `2.65 ms` sim / `3m10s` job) | pass (1/1, `243.64s` real / `2.65 ms` sim / `5m9s` job) | All 3 active together for `19,875` clocks; zero flag errors |

Other tests in those three modules (`replug_starts_again`, `pc_clock_error`, `receive_refuses_damage`,
`test_all_three_shifted_*`, etc.) were filtered out of this run. Setup and hold remain unchecked by Icarus 13 (static
timing covers those margins).

## How it works

Icarus cannot read the SDF file as it is: it stops at the paths of the SRAM ([issue 509](https://github.com/steveicarus/iverilog/issues/509)).
So `test_internal/gl_timing/sdf_to_list.py` turns the file into a plain list, and `path_delays.c` sets each delay through
the simulator's own interface. It sets 89,529 cell paths and adds 94,679 wire delays to them. It stops if the netlist lacks a path of the
list, and the count of missing paths was 0.

## Limits

- Setup and hold are not checked. Icarus cannot do it. A value that arrives too late gives a wrong result or an X in the
  test, and static timing covers the margin.
- If a path has several delays that depend on the other inputs, the slowest one counts, also at the fast corner.
- The last piece of wire into a pin that starts no path, such as D of a flip-flop, is left out: 5,142 wires, at most 0.014 ns.
- The SRAM has one delay for the whole output word, that of the slowest bit.
- These are short tests of six programs, not all of our tests.

SWD failed at first. The test read the pads exactly at the rising clock edge, and a real output changes some nanoseconds
after it. The test now reads half a clock later. It still passes on the Verilog, and the chip did not change.

## Files

| File | SHA-256 |
| --- | --- |
| `tt_um_tripwire.v` of the v1.1.0 release | `00f1e03fbb3b81d0828894f39eea6916e0af812ca094cb048ec1dcb652c7a4bd` |
| `nom_slow_1p08V_125C` SDF | `96d988d4b89d84c283226c92a7e5eaa56085d329b3f1bfc98e57cb0695e41842` |
| `nom_typ_1p20V_25C` SDF | `291af80e52c9b3994f018964f9c5fdba4b07b118c2a3096263755f47ecba2d9e` |
| `nom_fast_1p32V_m40C` SDF | `26c1c7f9d3703bfb17746d21e559c1e1a2f7b82a7ce8047d352f95bff832f86c` |

For step 5 of v1.2 (run `52448845945`):

| File | SHA-256 |
| --- | --- |
| `tt_um_tripwire.v` | `97070c7acfb78e0bb4642378e66aa13a2ab23d8ac8271962ab30c91c750ab71b` |
| `nom_slow_1p08V_125C` SDF | `fe88e30683dc654b686c5cd93c10e51270f1c2e4b847f0891b7817cc057c6269` |
| `nom_typ_1p20V_25C` SDF | `86372a63582d06d6070542b2050d21cfb9e2a3fd8754ea47c23bbbb08445db15` |
| `nom_fast_1p32V_m40C` SDF | `d5d63508414d342f0f3bd13d995a35c5863f5376eb43456bb520cf31eb0398d4` |

For the merged `v1.2-asic` layout used by Issue #63 (run `52488838736`, `5774e1fa`):

| File | SHA-256 |
| --- | --- |
| `tt_um_tripwire.v` | `97070c7acfb78e0bb4642378e66aa13a2ab23d8ac8271962ab30c91c750ab71b` |
| `nom_slow_1p08V_125C` SDF | `d8e422956bd3f12d82cdb415536fd68c972ec479aaede8d1a5169261edc40bcf` |
| `nom_typ_1p20V_25C` SDF | `9dd71bc220631025e074c06061a515ca3ba5650aff856582b926547d738a6232` |
| `nom_fast_1p32V_m40C` SDF | `76ad57f8de89caa393e43b58d00849ce2ecdcfdd5281c5872148209a1bcf045d` |

The SDF files of v1.1.0 are in the `GDS_logs` artifact of [the release's `gds` run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934).

## Run it

```sh
scripts/gl_local.sh                                       # once, to download Icarus 13 and the cell models
scripts/gl_timing.sh tt_um_tripwire.v runs/wokwi/final/sdf
scripts/gl_timing.sh tt_um_tripwire.v runs/wokwi/final/sdf slow:chip:test_l3:test_l3_jtag_idcode
```

A test takes 10 to 20 minutes.
