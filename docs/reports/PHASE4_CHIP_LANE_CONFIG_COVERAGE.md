# Native chip halted lane-store coverage

Both Icarus and baseline-matching Verilator pass 130 native host SPI bursts
(520 pattern word writes) into both halted lanes' twelve slot stores and four
constants. After each burst, all slot/constant vectors in both banks are checked:
524 checks establish stored values, slot word-three padding and isolation.
All unreset stores are initialized first. RUN/live remain zero. These checks
exercise real host decoding and native latch stores, not forced internal bits.

| Original chip-group inventory | Count |
|---|---:|
| Native directions | 26,312 |
| Original zero directions | 3,800 |
| Previously observed by pin configuration | 462 |
| Additional directly observed by lane-store writes | 553 |
| Observed union | 1,015 |
| Separate aggregate lean-state proof explanations | 94 |
| Still unreviewed | 2,691 |

The lane-store run alone hits 553 original zeros, all additional to the prior
pin-configuration run. There are 2,785 zeros across both directed runs, of
which 94 retain the separate lean disabled-state proof explanation. Each native
wildcard group record is counted once; no multiplicity or per-instance exercised
coverage is inferred. Original raw counters/denominators and line receipt remain.

The [receipt](phase4_chip_lane_config_coverage.json) binds both checked collectors,
passing XMLs, exact native counter inventories, current sources, original and
prior/new raw evidence, prior pin review, matching tool and lean-state proof.
Thirteen checker tests reject wrong/incomplete counts, parameters, booleans,
missing sources, changed IDs, overlapping observations and contradictions to
claimed zero-state explanations. Raw output remains ignored in
`build/phase4-chip-lane-config/`.

The test keeps lanes halted and does not establish instruction execution,
protocol rates, routed timing, all toggle closure or Phase 4 acceptance.
Separate functional CI includes it; current additions have no fresh remote CI.
