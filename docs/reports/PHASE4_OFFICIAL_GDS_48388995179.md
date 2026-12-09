# Official GDS candidate result — 48388995179

Run [48388995179](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48388995179)
hardens the D-211 TX late-cursor candidate at source revision `d59d5154` with
the unchanged official workflow and frozen physical configuration. It reached
final signoff and failed only the slow-corner setup checker. Precheck, gate-level
tests and viewer were skipped because the GDS job failed.

| Check | Result |
|---|---:|
| Slow setup WNS, `nom_slow_1p08V_125C` | −0.789486 ns |
| Slow setup violating paths | 4 |
| Fast hold slack | +0.121378 ns; 0 violations |
| Slow hold slack | +0.715132 ns; 0 violations |
| Routing DRC / antenna | 0 / 0 |
| Full-GDS KLayout DRC | 0 |
| LVS | pass |
| Slew / capacitance violations | 0 / 0 |

Against official run 48120028489 (−1.433854 ns, eight setup paths), the
candidate improved slow setup by 0.644368 ns and removed four violating paths.
It did not close setup timing, so it is not a green GDS result and no Phase 4
gate is closed by this run.

The four remaining worst paths launch at
`u_chip.g_unit[0].u_cfg.g_word[4].g_stored.g_bit[8].g_latch.q` and end at the
`last_seq` registers of fabric consumers `u_c2`, `u_c1`, `u_c8` and `u_c3`.
Their reported slacks are −0.789486, −0.246875, −0.099234 and −0.018471 ns.
The launch bit is period configuration bit 8 (global pin-config bit 72). This
is a configuration-to-fabric control path; the TX arithmetic change addressed
the seven U2 cursor paths from the earlier run, not this remaining path group.
Preserve the legal live pin-reconfiguration contract; do not false-path these
latches or change timing constraints.

The final slow-corner `max.rpt` shows the critical c2 path taking 21.889063 ns
against 21.099577 ns required. The period bit enters the BITSYNC resync
decision, then the corrected bit-boundary predicate, SYNC-start status-event
logic, producer load and the tap-port `last_seq` update. The other three paths
share this launch cone. The path includes four inserted hold-delay cells with
2.633 ns combined reported delay; they are present for hold repair, so this is
not evidence that they can simply be removed.

The proposed RTL optimization changes only the `bnd` predicate in
`src/trw_pin_bs.v`: it computes the corrected boundary boolean from each
branch instead of muxing a 25-bit corrected timer into a second wide compare.
It does not change `tb_r`, resync state, output timing, physical settings or
acceptance gates. A Yosys SAT miter proved old and new predicates equivalent
for all 25-bit timer values and all input-control values, including wraparound.
Under the local generic Yosys mapping, the period-bit path depth fell 36→31
logic levels to `bnd`, 35→33 to `smp`, and 48→46 to `rx_load`; the BITSYNC
module grew by 8 generic cells (3350→3358). These are screening indicators,
not a PDK timing result.

The candidate passed all 21 FULL-unit BITSYNC tests on Icarus 12 and Verilator
5.053, the top-level UART/SPI/I2C replay tests on Icarus with local sigrok
decoding disabled, and Verilator RTL lint. The local `sigrok-cli` exits zero
but prints no version or protocol-decoder output; the same UART/SPI/I2C tests
fail their optional external-decoder assertions on the untouched baseline for
that reason. No Phase 4 or physical gate is closed by these local results.

SRAM/signoff observations:

- The current run completed SRAM power-grid and detailed-routing stages,
  the power-grid violation checker reported clear, LVS passed, and KLayout DRC
  reported zero errors. There is no SRAM signoff violation reported by these
  checks.
- Detailed routing emitted 47 `DRT-0418` warnings that SRAM macro terminals
  have no pins on the routing grid. The warnings are not reported as fatal
  route violations; LVS and KLayout pass. All 47 terminal names exactly match
  the warning inventory in successful official run 47200778860. This is a
  recurring macro pin-access warning, not a new SRAM regression in this run.
- The official config intentionally skips Magic DRC under D-185 because the
  checker reports unsupported SRAM abstract markers. Therefore this run does
  not establish zero raw Magic markers. Full-GDS KLayout DRC remains enabled
  and required; no gate was weakened for this candidate.

Next physical work: evaluate this single RTL candidate in the unchanged official
GDS workflow. It is not adopted as qualified until the real PDK flow shows
improved setup while preserving the existing positive hold and zero DRC,
antenna, LVS, slew and capacitance results. If it does not improve final routed
setup, discard it and profile the next path segment from the retained reports.
Do not change `src/config.json`, the official workflow, SDC or SRAM policy to
make this run pass.
