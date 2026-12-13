# Fresh fixed-hardware directed coverage

All groups run the exact combined-fix7c75db9e hardware with the same pinned
Verilator5.049 as the fresh baseline. [48939293933](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48939293933)
passes95 existing directed tests. [48940158186](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48940158186)
refreshes only host with both existing readback/transaction tests; the five
other passing groups are retained. Latest per-group inventories total96 tests.
No failures or skips. [Six-group review](phase4_fixed_directed_review_48939293933.json)
and [superseding host review](phase4_fixed_host_review_48940158186.json) check
all candidate source hashes, exact native identities, historical orchestration
Git objects, raw artifact hashes, XML inventories and emitted witness inputs.

| Group | Original zero directions | Newly exercised | Source/fixture/proof explanations | Unresolved |
|---|---:|---:|---:|---:|
| Host | 694 | 422 | 272 | 0 |
| Lane | 677 | 672 | 5 | 0 |
| Pad owner | 17 | 1 | 16 | 0 |
| Full pin unit | 1473 | 1401 | 65 | 7 |
| Lean pin unit | 1395 | 580 | 815 | 0 |
| Chip native groups | 3800 | 1565 | 976 | 1259 |

The [source-only review](phase4_fixed_source_constant_review_48892549945.json)
re-executes mask/encoding/fixture checks on the fresh baseline. Its explanations
are not new hits. The final directed review also revalidates the existing native
lean-TX reset-qualified PDR receipt, all unchanged proof inputs and raw logs/
witnesses/statuses. This explains94 state directions in the exact component
and exact corresponding chip aggregate groups. The chip source mapping uses
checked FULL/cache/reset wiring and exact metadata aliases, not inferred
per-instance hits. No duplicate credit is given to exercised/source/proof points;
observations contradicting a proposed constant explanation are rejected.

Original counters and denominators remain intact. Native wildcard groups and
initialization limits remain. The older directed-counter totals are not imported.
Fresh line coverage remains987/990 (99.70%); these are separate checks. The wider
functional matrix, full/lean dynamic remainder and chip review stay open. No
complete Phase4 coverage gate or fourth exit item is accepted.

## BITSYNC status queue

[Reset follow-up](phase4_status_queue_49174635363.json) adds the two falling
directions of st_d bits 0 and 12 after the queued events drain. These are
reset transitions. Seven collision-related directions remain.

[Run 49173594214](phase4_status_queue_49173594214.json) passed the blocked
refusal and SYNC delivery case on Icarus and Verilator. The candidate and
overlay hashes, XML and native counter identities were checked against the
15-point inventory. Rising st_d bits 0 and 12 and both directions of st_d
bit 14 and st_wait_data bit 12 give six new hits. Nine directions remain.
The earlier inventory below describes the parent before this run.

## Later BITSYNC status-source explanation

The [native status-source PDR](PHASE4_BS_STATUS_EXCLUSION.md) and exact mapping
receipt explain two additional full-pin and two U0-chip zero directions for
`st_third`, with no new counter hits. A subsequent [native carrier timer PDR]
(PHASE4_CARRIER_BOUND.md) proves `ct[24]` zero under the coherent P-G25
predicate; exact raw counters confirm its two full-pin directions remain
zero. The local source-bound review moves full-pin unresolved from17 to15;
chip remains1367 and lean0, with no new hits or denominator changes. The
carrier proof and independent review passed in cloud run49147319059. The two-source
`st_second` exclusion is
false under arbitrary static configuration (run49140793157 counterexample),
so that signal remains dynamic/unresolved. The overall coverage and matrix
gates remain open.

The [exact remaining inventory](phase4_full_pin_remaining_inventory.json)
reconciles the 19-point parent with the accepted `st_third` and `ct[24]`
explanations and confirms the other 15 directions are still zero in both raw
counter sets. All are in the full-unit BITSYNC status logic. Four directions
belong to the equivalent `st_second` and `st_clash` expressions. The retained
collision witness is a starting point for a native test of those expressions.
The remaining eleven belong to `st_d`, `st_second_data` and `st_wait_data`.
Their review also needs to account for whether the collision reaches the status
queue or is dropped under backpressure. This inventory gives no new credit.

## Additional exact component identity review

The [source-identity addendum](phase4_pin_identity_addendum_48892549945.json)
reproduces the accepted parent reviews, raw artifacts, native counter identities,
XML cases, witnesses and existing disabled-state proof before adding22 source
explanations. It changes no counts or denominators and gives no new exercised
credit. Full-pin adds five constant-one high bits of an unsigned17-bit subtract
of a12-bit delay. Lean adds the same five, six ordinary/no-BITSYNC tag-bit
directions, four Boolean diagnostic directions and two disabled-carrier cached
state directions after reset/update. Only exact component aliases are classified;
there is no chip wildcard or per-instance transfer. Four reviewer guard tests
check bounds, direction, hierarchy, full/lean separation and changed-source
refusal. Remaining dynamic gaps are133 full-pin,31 lean-pin and1446 chip.

## Newly exercised native paths

[49013040430](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49013040430)
passes all12 targeted cases across both FULL settings and both native simulators.
The [independent review](phase4_pin_remaining_review_49013040430.json) revalidates
all accepted parent evidence,422 unchanged candidate inputs, the explicit new
test overlay/orchestration Git objects, exact XML/witness inventories, all raw
artifact hashes and baseline-identical Verilator5.049. Exact native identities
show15 newly exercised formerly-zero directions per component: SAMPLE collision,
odd fractional residue, upper shift-register bits and one pending-argument bit.

The table now includes those actual hits:118 full-pin and16 lean-pin unresolved.
Original denominators, source/proof explanations and raw counters are unchanged.
No source/proof point is contradicted; no chip or per-instance wildcard credit
is transferred. Chip1446 and wider functional-matrix obligations remain open.

## Pending actions and cursor horizon

[49041973647](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49041973647)
passes12/12 native cases across both simulators/FULL settings. The
[independent review](phase4_pin_pending_review_49041973647.json) reproduces the
entire prior acceptance chain and checks422 original inputs, exact overlays,
Git bindings, XML, raw hashes and emitted functional witnesses. Seven newly
exercised directions in each component cover pending-command kind/arguments
and signed cursor-horizon backpressure. Full118->111 and lean16->9; chip1446
is unchanged. Native raw counters and original denominators remain intact.
Lean's remaining points are eight native RX framing directions and pl_zero's
falling direction. A new native framing-state proof is prepared but no proof
or new source explanation is accepted yet. Matrix/coverage gate stays open.

## Retained framing and derived bounds

[Native RX49042540358](PHASE4_PIN_BOUND_REVIEW.md) independently accepts
unbounded PDR, two covers and two actual semantic FAIL/VCD controls. Exact
component mapping explains eight retained framing directions per component,
not exercised hits. Six BITSYNC zero-extension directions explain full-pin
zeros; accepted lean pt/ps state bounds imply pl_zero never falls. Final lean
component inventory:580 exercised +815 explained =1395 original zeros, none
unresolved. Full:1321 exercised +55 explained +97 unresolved =1473. Chip1446
and wider protocol matrix remain open; no fourth Phase4 exit item is ticked.

## Chip aggregate source/proof bound review

The [new exact chip review](PHASE4_CHIP_BOUND_REVIEW.md) reproduces the original
fresh chip campaign and native framing acceptance, then checks exact native
aggregate aliases and actual FULL/cache/FRAC/reset/config wiring. It accounts
for71 additional source/proof zero directions:1565 exercised +860 explained
+1375 unresolved =3800 original zeros. Shared records are counted once, never
expanded to individual units; component traffic is not chip coverage credit.
Original counters/denominators stay intact. Full97/lean0 and wider matrix
remain separate; the overall coverage gate stays open.
