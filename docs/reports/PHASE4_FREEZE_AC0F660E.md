# Phase 4 freeze candidate

The freeze candidate is `ac0f660e0fec4c66fe477c66ecccaf2ac06ab5ba` on
`main`. It includes the accepted [coverage closure](phase4_coverage_closure.json)
and the [L5b CI evidence](phase4_l5b_combined_ci_1412f52b.json). All
physical inputs, the board configuration and the official GDS workflow
match main revision `0a8192f5`, the source of the prior passing physical
run. That prior run provides a reference for timing and runtime.

| Freeze requirement | Candidate evidence |
| --- | --- |
| Top-port tests | [50909740538](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50909740538) |
| Documentation | [50909740531](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50909740531) |
| Lint | [50909740664](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50909740664) |
| Unit | [50909740778](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50909740778) |
| Formal | [50909740657](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50909740657) |
| Official GDS, precheck, gate-level tests and viewer | [50911089914](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50911089914), dispatched manually on the pinned main commit |
| Basys 3 routed build | [Passed in Vivado 2025.2](phase4_freeze_basys3_ac0f660e.json) on the exact candidate. The 20 ns core clock met +2.791 ns setup and +0.059 ns hold. All 12,189 routable nets routed, DRC reported zero violations, and bitstream generation completed. |

All required CI passed on the freeze candidate. The four official GDS
jobs passed, with 2 h 45 min 46 s for hardening. The [AREA row](AREA.md)
records the reported final metrics. The [archive and Pages receipt](phase4_freeze_official_ac0f660e.json)
binds the official submission to the commit and records byte-for-byte
matches for both layouts served by Pages. The
[freeze release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/freeze-rtl)
contains the official submission ZIP.
