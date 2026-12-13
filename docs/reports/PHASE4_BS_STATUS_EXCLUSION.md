# BITSYNC three-source status exclusion

Cloud run [49141912651](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49141912651)
passes unbounded ABC PDR for the native invariant `!st_third` after reset under
arbitrary static configuration and arbitrary operational inputs. The exact
formal source snapshot, task configuration, SBY status and solver log were
independently regenerated/reviewed from the archived `d9eb25f6` source tree;
see [acceptance receipt](phase4_bs_status_exclusion_acceptance_49141912651.json).
The proof ran in under one second by SBY's integer elapsed-time field. It has
no covers or fault controls and makes no protocol or whole-chip claim.

An earlier broader attempt [49140793157](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49140793157)
found an actual step-7 counterexample to `!st_second`: readback and peer-sync
status events can coincide under arbitrary static configuration. That broader
claim remains false. The `st_third` theorem is narrower and does not suppress
or classify `st_second`.

The [separate coverage mapping receipt](phase4_bs_status_coverage_review_49141912651.json)
binds the theorem's unchanged RTL hash to exact full-pin and U0-chip hierarchy
identities in the accepted coverage chain. It explains two previously
unresolved transition directions in each scope, with no new hits:

- Full-pin: 19 → 17 unresolved.
- Chip: 1,369 → 1,367 unresolved.

Original counters and denominators are unchanged. Coverage remains open, as do
the wider firmware matrix and L5b program proofs. Integrated rerun49143012576
passed PDR but its independent acceptance step failed because the workflow had
not appended the pinned OSS CAD Suite `bin` directory, so `sby` was unavailable
to the read-only reviewer. The separately reviewed49141912651 artifact above
was accepted with that path present. The workflow path fix is published in
4cc755bc; rerun49144281243 is queued.
