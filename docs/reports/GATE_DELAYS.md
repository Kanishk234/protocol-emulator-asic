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

For step 5 of v1.2:

| File | SHA-256 |
| --- | --- |
| `tt_um_tripwire.v` | `97070c7acfb78e0bb4642378e66aa13a2ab23d8ac8271962ab30c91c750ab71b` |
| `nom_slow_1p08V_125C` SDF | `fe88e30683dc654b686c5cd93c10e51270f1c2e4b847f0891b7817cc057c6269` |
| `nom_typ_1p20V_25C` SDF | `86372a63582d06d6070542b2050d21cfb9e2a3fd8754ea47c23bbbb08445db15` |
| `nom_fast_1p32V_m40C` SDF | `d5d63508414d342f0f3bd13d995a35c5863f5376eb43456bb520cf31eb0398d4` |

The SDF files of v1.1.0 are in the `GDS_logs` artifact of [the release's `gds` run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934).

## Run it

```sh
scripts/gl_local.sh                                       # once, to download Icarus 13 and the cell models
scripts/gl_timing.sh tt_um_tripwire.v runs/wokwi/final/sdf
scripts/gl_timing.sh tt_um_tripwire.v runs/wokwi/final/sdf slow:chip:test_l3:test_l3_jtag_idcode
```

A test takes 10 to 20 minutes.
