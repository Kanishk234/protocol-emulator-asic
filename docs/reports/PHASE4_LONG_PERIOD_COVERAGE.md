# Wide timed SHIFT prefix and restart coverage

December 7, 2026. All sixteen native cases pass: four periods on full and lean
units, each on Icarus and original-matching Verilator. Qualified RTL is unchanged.

The suite submits an actual two-bit DATA command at clock 10 with period
FFFFFF/FFFF00/AAAAAA/555555 hex. It checks every pad value from clocks 5 through
270, then performs a real configuration rewrite and checks restart release.
Native command history, absence of unexpected RX publication and absence of
late/overrun flags are checked. These are **finite prefix/restart checks**, not
complete long-burst duration, maximum-rate or physical timing evidence.

[Source-bound receipt](phase4_long_period_coverage.json) checks all XML cases,
collectors, exact simulator versions, previous source/artifact receipts and native
counter identities. The fresh Verilator processes use retained original-matching
compiled benches with source-bound binary/manifest provenance. No older compiler
or old simulation result was substituted.

| Exact original baseline review | Full | Lean |
| --- | ---: | ---: |
| Total native directions, unchanged | 7,426 | 4,404 |
| Original zero directions | 1,473 | 1,395 |
| Additional observations from this campaign | 4 | 78 |
| Combined observed original zeros | 1,091 | 435 |
| Separate source explanations | 36 | 695 |
| Separate disabled-state proof explanations | 0 | 94 |
| Remaining unresolved original zeros | **346** | **171** |

Source/proof explanations remain separate from observations. Each native counter
is counted once; no component observations transfer to chip instances. The lane
baseline review is independently complete, while whole-chip and wider matrix
review remain open. Phase 4 stays 3/9.

Raw artifacts remain ignored under `build/phase4-long-periods/`. Ten checker
tests reject wrong FULL/period/command/check counts/source inventory and changed
native identities or duplicate union accounting. Local acceptance:

```sh
source .venv/bin/activate
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_long_period_coverage.py
```

Our separate functional workflow runs the native test on both full/lean units
and simulators. Those pinned-tool CI runs are separate from this local matching-
compiler coverage comparison. Publication and fresh remote CI remain outstanding.
