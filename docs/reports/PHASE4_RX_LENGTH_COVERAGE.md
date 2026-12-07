# Native RX word-length override coverage

Every RX SETN encoding (0–31) passes on full and lean native pin units, in both
bit orders, on Icarus and baseline-matching Verilator. Each of eight cases
checks 32 actual TX commands and 64 received words, including exact command
and publication clocks. Encodings 0 and 17–31 clamp to 16 as specified. Two
successive words check that the override persists instead of alternating the
configured eight/one-bit phases. Asymmetric words distinguish bit order.

| Exact inventory | Original zeros | Config | RX words | Pads | RX lengths | Source | Proof | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Full: 7,426 directions | 1,473 | 871 | 60 | 32 | 20 | 36 | 0 | 454 |
| Lean: 4,404 directions | 1,395 | 237 | 66 | 34 | 20 | 695 | 94 | 249 |

Length traffic alone observes 80 full/86 lean original zeros. Only 20 in each
are additional to configuration, RX words and pad inputs; those are native
`fo_n`/`rxset_n` directions. The table is disjoint, retaining original counters
and denominators. Source/proof explanations remain separate from exercised
hits. No component-to-chip or physical-instance credit is inferred.

The [receipt](phase4_rx_length_coverage.json) binds eight checked collectors,
four passing two-case XMLs, original/prior/new native counters, source hashes,
prior pad review, lean proof and matching tool version. Fourteen checker tests
reject partial/wrong lengths, words, clocks, boolean observations, parameters,
source omissions, changed identities and overlapping credit. Raw output stays
ignored in `build/phase4-rx-lengths/`. Finite drained component traffic does not
prove arbitrary streams, protocol conformance, physical timing or the whole
coverage gate. Separate functional CI includes these cases; fresh CI is pending.
