# Plan for v1.2-asic

**`main` with v1.1.0 is our entry. This branch is the next chip.** The goal is to fix all 20 known faults and to settle
every open issue and pull request. It replaces `main` only if it passes everything at the end of this page. If it does
not, we submit v1.1.0 and lose nothing.

## Rules

1. From December 29 to January 10, nobody pushes to `main` or merges into it.
2. Work in steps, not all at once. Pull request #23 put 13 fixes into one layout. It missed the timing by 1.06 ns on 53
   paths, and nobody can say which fix cost how much.
3. Each step gets its own branch, made from `v1.2-asic`, for example `v1.2-asic-reload`. Steps on different branches can run
   their layouts at the same time. A second push to the same branch that touches `src/` cancels the layout that is running.
4. A step comes into `v1.2-asic` only when its tests, its proofs and its layout pass. Then `v1.2-asic` gets a layout of its
   own, because two steps that pass alone can fail together.
5. Each fault gets a test that fails on v1.1.0 and passes with the fix. Where the specification has to change, write the
   proposal in `DECISIONS.md` and ask first.
6. `repo-audit` and the proofs that name the exact v1.1.0 source will fail as soon as `src/` changes. Leave them red and say so.
   Do not loosen a check to make it green.
7. After each layout, start the workflow `official-timing-audit` with the number of its run. Its result is the margin to compare
   with 0.57 ns. The layout's own files show 0.0 for setup even in v1.1.0, because the paths through latches hide the rest.
8. If two layouts fail for the same reason, stop that step.

## Steps

The order puts first what a user notices, and leaves for later what can cost timing.

| Step | What | Faults ([BUGS](../BUGS.md)) | Where | Fix written? |
| --- | --- | --- | --- | --- |
| 0 | Find out why the timing is tight. No chip change. In #23 most of the paths that failed start at the settings of pin unit U0. The slowest paths of v1.1.0 start there too, says #32 | none | issue #32 | no |
| 1 | **Load a second program without a reset**, and keep tag and data of the host output together | #157, #167 | `trw_lane.v`, `trw_host.v`, `trw_chip.v` | yes, in #23 |
| 2 | I2C targets answer after a controller stops early (D-215 in #23) | none, a limit of the simple program | `trw_chip.v`, `trw_pin_unit.v` | yes, on `i2c-hw-fix`. Its [layout passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51864024360) alone. Its margin is not measured yet |
| 3 | Pin units, receive and send | #160, #165, #172 | `trw_pin_rx.v`, `trw_pin_tx.v` | yes, in #23 |
| 4 | U0 bit sync, first half | #158, #159, #161, #162, #163, #164, #166, #173 | `trw_pin_bs.v` | yes, in #23 |
| 5 | The faults that the proofs found later | #182, #185, #186, #187, #188, #189, #190 | `trw_pin_bs.v`, `trw_pin_tx.v` | **no** |

If step 0 finds logic that depends only on settings, moving it off the slow paths is a step of its own, before step 4.
Steps 4 and 5 change the block with the least time to spare, so expect trouble there. If step 4 fails, split it.

**After the faults, one at a time, and only with time to spare:**

| Idea | From | What we know |
| --- | --- | --- |
| Fairer lane scheduling | #11, #22 | #22 tries it on copies of the chip, and its tests are in this branch. The chip itself keeps its scheduler. A switch would make an urgent rule wait sometimes, so the 7-clock proof has to be done again |
| Faster host link | #8, #17 | Works with one program only (`uart_rolling_capture`) and one session per reset. Its layout had the link switched off, so the timing with the link on is not known |
| 60 MHz | #34 | Needs about 2.8 ns more, by its own estimate |
| Reaction in 5 clocks instead of 7 | #35 | Works against 60 MHz. The proof of the reaction time has to be done again |

These four are not part of the fault fixes. We do not expect them by January 10.

## Every open issue and pull request

| | What happens to it |
| --- | --- |
| #33 | Step 1 closes it |
| #32, #13 | Step 0, then the layouts. The power part of #13 is in #27 |
| #23 | Source of steps 1 to 4. Close it when they are in |
| #14, #25 | #25 is in this branch. The rest of #14 is the regression of the combined chip, after the layouts |
| #8, #17, #11, #22, #34, #35 | The ideas above. What is not done by January 10 stays open, for after the competition |
| #22, #24, #26, #27, #36, #28 | In this branch: tests, tools and reports, no chip change. #26 describes an older `main`. If v1.2 does not make it, they go to `main` from their own pull requests |
| #29, #30 | Firmware and warnings that need no new chip. Not done yet |
| #18, #31 | Need the FPGA board, so not before January 10 |

## Dates

| Date | What |
| --- | --- |
| until January 8 | Steps, in order. The last new layout starts on January 8 |
| January 10 | Kanishk and Krithik are back. The team decides |
| January 11 | Our own date for submitting |
| January 18 | Deadline of the competition |

Issues #33 to #35 ask for a written yes from Kanishk and Krithik before a layout starts. Kanishk asked for this branch and for
the fault fixes on December 28. Krithik's yes is still open.

## When it may replace `main`

All of these, on the same commit:

- [ ] The official Tiny Tapeout flow, precheck and gate-level tests pass at 50 MHz, with no violation in any corner.
- [ ] The slowest path has at least 0.57 ns to spare in the slow corner, as v1.1.0 has.
- [ ] Every fault that we call fixed has its test, and random programs agree with the model without that known difference.
- [ ] All proofs pass on the new source, and the gates are proven equal to the new Verilog.
- [ ] The recorded simulations and the runs with real delays pass on the new netlist.
- [ ] `repo-audit` is bound to the new source, and all workflows are green.
- [ ] The tests on the FPGA board are repeated with the new chip. This needs Krithik and the board.
- [ ] README, write-up and claims say what is true for the new chip. "The design has not changed since December 23" and the
      videos belong to v1.1.0.
- [ ] Kanishk and Krithik both say yes.
