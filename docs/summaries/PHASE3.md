# Phase 3: showcase firmware and deeper verification

**Complete on December 4, 2026.** All 11 exit items pass. Validated main revision `6f9c4aa` has green test, lint, unit, formal, docs and repo-audit workflows. The closing publication contains documentation and evidence only; its normal CI is checked before starting Phase 4 implementation.

## Goal

Show that TRIPWIRE can become useful programmable devices through firmware, and support those demonstrations with independent verification, compiler analysis and a full-design FPGA build.

## What we did

Built and checked an SRAM-backed I2C memory target at 400 kHz and 1 MHz, SPI memory behavior, standard/overdrive 1-Wire, PS/2 framing and a UART multicast showcase. Existing WS2812 and DShot programs retained their scoped verification evidence. Protocol behavior remains firmware on general primitives.

The verification combines our independent model, Icarus and Verilator RTL simulation, the actual routed netlist, required sigrok decoding, a third-party I2C controller and real UART/I2C/SPI recordings. Metamorphic tests check five relations under the timing and scheduling premises approved in D-191. These are finite demonstrations, not universal protocol conformance.

| Check | Closing evidence |
|---|---|
| Official main GDS, precheck, gate-level smoke and viewer | [47246278170](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278170), all four jobs pass; 10 prechecks and 3 smoke tests pass |
| Full routed protocol suite | [47269784566](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47269784566), 22/22 cases, no failures/skips |
| Additional routed showcases | [47269784558](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47269784558), 28/28 selected cases, no failures/skips; 180 software inputs bound |
| Required scoped formal properties | [Acceptance receipt](../reports/phase3_main_formal_acceptance.json); unbounded proofs, bounded covers and fault controls distinguished; latest main formal [47270260680](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47270260680) passes |
| Compiler analysis | [Compiler evidence](../CLAIMS.md#phase-3-compiler-gate-evidence), including at least 10,000 random programs in the declared traffic/graph scope |
| Full-design Basys 3 build | [Receipt](../reports/phase3_final_basys3_result.json): internal 50 MHz, +3.157 ns setup, +0.037 ns hold, zero routing/DRC findings |
| Complete unit workflow | [47270260626](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47270260626), Python, Icarus and Verilator jobs all pass |

Verification exposed BITSYNC status-preservation and shared host-write issues. D-192/D-193 fixes were adopted and physically requalified. The merged-output optimization restored setup closure, and the current physical engine required the reviewed D-196 SRAM abstract correction. Official workflow jobs and acceptance gates were preserved.

## What we found

The qualified core uses 8×4 CMOS5L tiles, two lanes, four pin units and 512×16 SRAM at a 20 ns clock period.

| Final physical measurement | Result |
|---|---:|
| Slow functional setup reserve | +0.359268 ns |
| Fast hold slack | +0.146527 ns |
| Required timing/electrical/antenna/power-grid/route DRC/KLayout/LVS violations | 0 |
| Detailed routing | 1h22m15s |
| GDS job | 2h48m41s |

[The fresh extracted audit](../reports/phase3_main_functional_timing_47268837447.json) reproduces the official corner slack with unchanged constraints. Ordinary all-endpoint setup worst slack is 0 ns because of latch endpoints; the positive functional reserve is a separate measurement. The final main netlist and routed ODB are byte-identical to the qualified candidate; GDS and SPEF differences are timestamp records only. [Main acceptance receipt](../reports/phase3_main_official_green_47246278170.json).

## Limits

The memory target is volatile and does not implement EEPROM write-cycle busy behavior. The original one-unit STOP-recovery limitation remains documented; the guarded program is the qualified recovery personality. Compiler guarantees and formal properties retain explicit traffic, configuration and scheduling premises. Routed functional replays have no SDF annotation. Full Magic DRC remains excluded under D-185, with required full-GDS KLayout checks passing. FPGA evidence covers the stated storage substitutions and internal clock, without board testing. No fabricated-chip, analog-pad, universal protocol, USB/Ethernet hardware or whole-chip formal claim is made.

## What is next

Phase 4 adds program-specific proofs, coverage closure, the 100-million-clock lockstep campaign, reaction/isolation checks and final release qualification. Its existing schedule rule defers optional CAN expansion after the missed November 30 entry date. Optional RTL additions are held; required bug fixes would still need requalification. Phase 5 packages evidence and user documentation, then Phase 6 submits the entry. No Phase 4 implementation has started in this closure.

**Takeaway:** the programmable architecture now has useful firmware demonstrations and source-bound verification on a green official main GDS; the next work is deeper verification and a controlled freeze.
