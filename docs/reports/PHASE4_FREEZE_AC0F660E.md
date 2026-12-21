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

Once the four official GDS jobs pass, bind the downloadable submission
artifact to the candidate through its `commit_id.json`. Record the
final area, route overflow, signed-off corner timing and violation counts,
and the job and workflow durations in [AREA.md](AREA.md). The GDS job
must complete within six hours. The release must use the candidate
commit and the verified archive from its run. Verify that the official
viewer deployment and live Pages site correspond to the candidate.

The current [Pages index](https://kanishk234.github.io/protocol-emulator-asic/)
responds and points to the Tiny Tapeout viewer. Its OAS hash differs from
the last qualified main archive. After the candidate's viewer job deploys,
compare both live `tinytapeout.oas` and `tinytapeout.gds` byte for byte
with the candidate's submission archive. The official viewer copies both
layouts directly from the submission.
