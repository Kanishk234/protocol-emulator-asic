# BITSYNC three-source status exclusion

Cloud run [49144281243](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49144281243)
passes unbounded ABC PDR for the native invariant `!st_third` after reset under
arbitrary static configuration and arbitrary operational inputs. The exact
formal source snapshot, task configuration, SBY status and solver log were
independently regenerated/reviewed; cloud and independent acceptance receipts
match exactly. See [acceptance receipt](phase4_bs_status_exclusion_acceptance_49144281243.json).
The proof ran in under one second by SBY's integer elapsed-time field. It has
no covers or fault controls and makes no protocol or whole-chip claim.

An earlier broader attempt [49140793157](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49140793157)
found an actual step-7 counterexample to `!st_second`: readback and peer-sync
status events can coincide under arbitrary static configuration. That broader
claim remains false. The `st_third` theorem is narrower and does not suppress
or classify `st_second`.

The [separate coverage mapping receipt](phase4_bs_status_coverage_review_49144281243.json)
binds the theorem's unchanged RTL hash to exact full-pin and U0-chip hierarchy
identities in the accepted coverage chain. It explains two previously
unresolved transition directions in each scope, with no new hits:

- Full-pin: 19 → 17 unresolved.
- Chip: 1,369 → 1,367 unresolved.

Original counters and denominators are unchanged. Coverage remains open, as do
the wider firmware matrix and L5b program proofs. Earlier integrated rerun
49143012576 passed PDR but failed its independent acceptance because `sby` was
missing from that step's PATH. The pinned tool path fix is published in
4cc755bc; corrected run49144281243 passes both proof and acceptance.
