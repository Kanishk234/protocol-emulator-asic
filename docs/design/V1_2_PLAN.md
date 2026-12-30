# Plan for v1.2-asic

**`main` with v1.1.0 is our entry. This branch is the next chip.** The goal is to fix all 21 known faults and to settle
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

First room in the timing, then the faults. Each step contains the ones before it.

| Step | What | Faults ([BUGS](../BUGS.md)) | Where | Where it stands |
| --- | --- | --- | --- | --- |
| 1 | **Make room in the timing.** The slowest paths of #23 and of the first three layouts here start at settings kept in latches, which pass a value on late. These settings are now in flip-flops (D-217) | none | `trw_pin_cfg.v` | [#37](https://github.com/Kanishk234/protocol-emulator-asic/pull/37), merged. Layout passes with 0.46 ns to spare |
| 2 | **The 13 faults of #23**, with three mistakes in its fixes corrected (#196 to #198). I2C targets answer after a controller stops early (D-215, D-216) | #157 to #167, #172, #173 | `trw_lane.v`, `trw_host.v`, `trw_chip.v`, `trw_pin_*.v` | [#38](https://github.com/Kanishk234/protocol-emulator-asic/pull/38), contains step 1, merged with step 4 |
| 3 | **The last seven faults**, which the proofs found later (D-218) | #182, #185 to #190 | `trw_pin_bs.v`, `trw_pin_tx.v` | [#39](https://github.com/Kanishk234/protocol-emulator-asic/pull/39), contains steps 1 and 2, merged. Layout passes with 0.86 ns to spare |
| 4 | **What the second verification pass finds.** So far one: after a clear without a reset, a word of the old program could reach the next one (D-219). And the end of the slowest paths is shorter (D-221) | #200 | `trw_pin_bs.v`, `trw_chan_port.v` | [#42](https://github.com/Kanishk234/protocol-emulator-asic/pull/42), merged, with steps 1 to 3 and #40. Its first layout missed the timing by 0.17 ns. The next one, with D-221, passes with 0.90 ns to spare |
| 5 | **What the reviewers find.** HDLC reception when the other side sends flags all the time, or after `FRAME` ends a frame early (D-222) | #210, #211 | `trw_pin_bs.v` | [#44](https://github.com/Kanishk234/protocol-emulator-asic/pull/44). Layout passes with 1.48 ns to spare |

This is not the order of the first version of this plan, which had five smaller steps. The proofs and tests of the pin units check
all fixes together, so splitting them would have meant writing each proof several times. If the layout of a step misses the timing,
that step gets split.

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
| #33 | Step 2 closes it |
| #32, #13 | Step 1 answers part of #32. The layouts show the rest. The power part of #13 is in #27 |
| #23 | It is in step 2. Close it when that is in |
| #14, #25 | #25 is in this branch. The rest of #14 is the second verification pass below |
| #8, #17, #11, #22, #34, #35 | The ideas above. What is not done by January 10 stays open, for after the competition |
| #22, #24, #26, #27, #36, #28 | In this branch since [#40](https://github.com/Kanishk234/protocol-emulator-asic/pull/40): tests, tools and reports, no chip change. #26 describes an older `main`. If v1.2 does not make it, they go to `main` from their own pull requests |
| #29 | Firmware for more speed with three protocols at once. Aditya works on it |
| #30 | Warnings for faults of v1.1.0. This chip does not have them, so it is only useful if v1.1.0 stays the entry |
| #18, #31 | Need the FPGA board, so not before January 10 |

## Dates

| Date | What |
| --- | --- |
| until January 8 | Steps, in order. The last new layout starts on January 8 |
| January 10 | Kanishk and Krithik are back. The team decides |
| January 11 | Our own date for submitting |
| January 18 | Deadline of the competition |

Issues #33 to #35 ask for a written yes from Kanishk and Krithik before a layout starts. Kanishk asked for this branch and for
the fault fixes on December 28. Krithik said yes by text message to Kanishk on the same day.

## A second verification pass, on the new chip

The same as for v1.1.0, and before January 8, so that a fault found by it can still be fixed. It runs on the source of step 4, and what a later step touches runs again on that step.

- [x] A critical review of every changed line, and of what the changes can do together. December 28: one fault, #200, fixed in step 4.
- [x] At least as many new random programs as for v1.1.0 (1,930), with new seeds and no known differences. 3,040 programs
      on step 4: two mistakes in the model, none in the chip ([report](../reports/RANDOM_LOCKSTEP.md)).
- [x] A proof that a cleared chip acts like a fresh one, whatever ran before (`scripts/formal_clear.py`). It found #203, a fault in the
      order of the host's writes. Fixed without a change of the chip (D-220).
- [x] The same for the power-up: any contents of all registers and stores, two clocks of reset and a load give the same chip. No fault found.
- [x] A list of what no proof looks at (`scripts/formal_proof_coverage.py`). It found four gaps in the proofs, now closed, and no fault in
      the chip. All 99 outputs of the blocks are fixed by a proof, and each of the 45 assumptions is proven, tested or explained.
- [x] New planted faults over the whole Verilog. Each one is noticed, or shown to have no effect. On step 4, 500 faults: 451
      noticed, 49 without an effect. On step 5, 500 more: 442 noticed, 58 without an effect ([report](../reports/PLANTED_FAULTS.md)).
- [x] Four reviewers with fresh eyes, who did not write any of it. Pin units: two faults, #210 and #211, fixed in step 5. The rest of the
      chip: no fault. The proofs: 14 of 76 new mistakes got past them, now all are found. The documents: one wrong sentence in
      the specification (#220, D-224), and stale numbers. All corrected.
- [x] The three suspicions that the reviewer of the pin units could not show. One was a hang of the CAN program (#217, fixed in the
      firmware), one a gap in the specification (P25), one is no fault: a glitch on an idle CAN bus is ignored or answered as CAN wants it.
- [x] What nearly all tests took for granted, a quiet line and whole messages. The chip starts in the middle of traffic
      (`test_start_in_traffic.py`), and a message is cut off or disturbed at many places, for CAN, HDLC and SPI at every bit
      (`test_cut_anywhere.py`). UART, SPI, CAN, HDLC,
      USB and Ethernet in both, I2C in the first and in `test_i2c_recovery.py`. On v1.1.0 the first of them finds #210.
      `test_start_in_traffic_2.py` adds DMX, Modbus, NMEA 0183, SBUS, SLIP, COBS, PS/2 and servo pulses. It found #219 in the PS/2 program.
- [x] All reference proofs, with all their planted mistakes, on step 5 ([CI run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845991), jobs `proofs`).
- [x] All programs, protocol tests and the public random draw on the new Verilog ([unit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52459546670), [protocols](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52459546933),
      job `programs-on-verilog` of [this run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52475193020)). Inputs that do not keep to the clock: 276 test cases, 0 fail
      ([report](../reports/INPUT_UNCERTAINTY.md)).
- [x] On the gates of step 5: equal to the Verilog, all 213 recordings (one of them in Icarus, BUGS #216), and 14 runs with real delays ([page](../reports/VERIFICATION_CLOSEOUT.md)).

It can show that we know of no fault. It cannot show that there is none.

## When it may replace `main`

All of these, on the same commit:

- [x] The official Tiny Tapeout flow, precheck and gate-level tests pass at 50 MHz, with no violation in any corner ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845945), step 5). The layout of the branch itself, with all steps merged, gives the same netlist ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52488838736)).
- [x] The slowest path has at least 0.57 ns to spare in the slow corner, as v1.1.0 has. Step 5 has 1.48 ns ([audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52474547861)).
- [x] Every fault that we call fixed has its test, and random programs agree with the model without that known difference.
- [x] The second verification pass above is done, and every fault it found is fixed.
- [x] All proofs pass on the new source ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52475193020)), and the gates are proven equal to the new Verilog.
- [x] The recorded simulations and the runs with real delays pass on the new netlist.
- [ ] `repo-audit` is bound to the new source, and all workflows are green.
- [ ] The tests on the FPGA board are repeated with the new chip. Inside the FPGA: done on December 29 with step 5, all pass
      ([results](../../fpga/pynq-z2/RESULTS.md#the-v12-chip)). The demos with real devices are open. They need Krithik and the board.
- [x] README, write-up and claims say what is true for the new chip. December 29. The videos belong to v1.1.0, and they say so.
- [ ] A release v1.2.0 with its files. Then `SUBMISSION.md`, `BASELINE.md`, the reviewer kit and the first lines of
      [the verification page](../reports/VERIFICATION_CLOSEOUT.md) name it as the submitted chip. They name v1.1.0 until then.
- [ ] Kanishk and Krithik both say yes.
