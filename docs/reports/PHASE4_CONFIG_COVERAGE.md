# Native configuration coverage checkpoint

Directed configuration tests pass on Icarus 12 and the baseline-matching
Verilator 5.053 (`v5.052-80-g0bad0faca`). They add exercised observations on the
unchanged RTL. The coverage gate remains open; these tests keep units inactive
and make no protocol-waveform, routed-timing or formal claim.

| Native inventory | Original directions | Original zeros | Newly observed zeros | Still zero in both runs | Separate source explanations | Unresolved after both reviews |
|---|---:|---:|---:|---:|---:|---:|
| Full pin component | 7,426 | 1,473 | 871 | 602 | 36 | 566 |
| Lean pin component | 4,404 | 1,395 | 237 | 1,158 | 695 | 463 |
| Chip native groups | 26,312 | 3,800 | 462 | 3,338 | Not applied | Not fully reviewed |

Each row is its own exact identity inventory, including native source location,
hierarchy, page, bit and direction. Rows cannot be pooled into a chip percentage.
Chip wildcard hierarchy groups remain grouped; they do not establish per-unit
coverage. Prior source explanations are disjoint from the newly observed hits
in each component row. Original raw counters and denominators are preserved.
The line-coverage receipt is unchanged, not relabeled as a new run.

`test_internal/pin/test_pin_config_boundaries.py` performs 201 native latch
writes and 1,206 checks per parameterization. All 307 full-unit and 119 lean-unit
stored bits rise and fall. Checks cover exact masks, word isolation, invalid
addresses, cached sample-delta arithmetic, carrier and BITSYNC activation.
Two scratch RTL controls actually fail assertions: corrupting sample delta and
masking one stored bit. Production RTL is unchanged.

`test_internal/chip/test_chip_config_boundaries.py` sends 28 host-SPI bursts,
616 counted pattern-word writes and 464 internal checks. It first initializes
all latches, then observes all four configuration banks after each burst. All
307/119/119/119 stored bits rise and fall; cache values, bank isolation, halted
RUN and clear flags are checked. This is a white-box test in `test_internal/`,
not a top-port-only or qualified gate-netlist test. It has no separate chip
mutation-control campaign; component controls apply only to the component bench.

The [pin receipt](phase4_pin_config_coverage.json) and
[chip receipt](phase4_chip_config_coverage.json) bind current sources, both
simulator collectors/XML, original and directed raw counters, verification
scripts, and matching tool identity. Acceptance rejects incomplete checks,
source mismatches, skips/failures, and changed native counter inventories.
The old manifest omitted `scripts/ci/promoted_rtl.vlt`; exact bytes were checked
against both recorded source revisions before accepting comparability.

Raw evidence remains ignored in `build/phase4-pin-config/` and
`build/phase4-chip-config/`. The tool asset was release `2026-09-14`, asset
562687393, SHA256 `441b08c30788665be6f7e46d82211dc4849d69e0db613884fef69e7f5df39fb0`.
Only matching Verilator/runtime files were extracted under `/tmp`; system
Icarus remains first on PATH. Use the project venv to reproduce acceptance:

```sh
python scripts/ci/phase4_pin_config_coverage.py --verilator /path/to/matching/bin/verilator
python scripts/ci/phase4_chip_config_coverage.py --verilator /path/to/matching/bin/verilator
```

Our separate functional workflow now includes full/lean component and chip
configuration blocks on both simulators and retains their raw coverage.
That workflow change is local and has no fresh CI result. Chip, remaining
component/lane toggles and the wider protocol matrix still need closure.
