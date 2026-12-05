# Phase 4 freeze readiness

The hardware remains qualified by official main run 47246278170. Phase 4 is
still open. Verification and firmware changes in this phase have not changed
RTL, SRAM/clock/pin configuration, tile size or official workflows.

| Exit item | Current evidence | Remaining acceptance |
|---|---|---|
| CAN scope | D-197 approved | Complete |
| Long lockstep | 100 million compared clocks, run 47367321046 | Complete on unchanged campaign inputs |
| Reaction and isolation | Approved conditional properties, run 47422478258 | Complete within D-199/D-200 premises |
| Program proofs | Default 8N1 receive composition; native SPI and I2C lemmas | Finish SPI/I2C wire/program composition and compiler-bound comparisons; keep new 8E1 scope separate |
| Coverage | 99.70% source lines; lane/channel/pin/rotation bins; accepted finite firmware matrices; host/pad-owner zero-counter review | Finish chip, full/lean pin-unit and lane toggle review and the wider protocol matrix audit |
| Freeze revision CI | All seven push workflows pass at 71a7200; nightly passes at 7defd5d on unchanged campaign inputs; new coverage changes need CI | Select the final revision after verification closes, and require every listed workflow plus Basys 3 on that same revision |
| Official freeze GDS and area | Prior physical baseline remains valid | Manually run the unchanged official flow on the chosen freeze revision; record final AREA row and job duration |
| Tag and release | Not published | Publish freeze-rtl and matching GDS assets only after all required checks pass |
| Viewer | Previous qualified design available | Confirm Pages displays the frozen revision |

The next physical run belongs after the proof and coverage work. A passing local
proof, decoder or gate simulation does not replace extracted setup/hold,
electrical, antenna, DRC, LVS or Tiny Tapeout precheck acceptance.

Before freezing, compare the physical input manifest with the qualified one.
If a verification-found bug requires RTL or configuration changes, log the bug
and decision, make one hardware change per qualification, and recheck affected
firmware/proof evidence. No speculative hardware improvement is required by the
current firmware experiments.

The [session handoff](../HANDOFF.md) records the new two-byte SPI and first-address
I2C proofs, nine-clock ACK window, directed host coverage, firmware timing fixes
and the final qualified replay passing 35/35. These narrow evidence additions
do not close any compound exit item: Phase 4 remains **3/9**.
