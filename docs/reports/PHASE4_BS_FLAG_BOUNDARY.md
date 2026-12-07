# BITSYNC maximum-run flag boundary

Coverage tests found a P27 implementation bug at STUFF_N=15. Icarus and
Verilator both pass the7/14 lower controls and fail15 in both orders. The
oracle expects three exact16-bit payload words followed by the closing verdict.
Current RTL emits an additional opening word and later erroneous status traffic.
IDLE_BITS31 satisfies the documented minimum, and15 is a legal four-bit setting.

The root cause is the saturated four-bit run counter. Once f6 records the
STUFF_N+1 bit, s_due remains true at 15. The following bit is handled as another
stuff decision before the pending flag/abort decision. D-206's isolated
[one-expression candidate](patches/bs_flag_max_run.patch) qualifies s_due with
!f6. No state or protocol-specific logic is added. It has not been adopted into
the RX qualification branch or main.

The [review receipt](phase4_bs_flag_candidate_review.json) binds:

- Six old-source boundary cases on each simulator: four passes, two actual
  assertion failures at 15. These remain failing regressions, not accepted hits.
- Candidate full-unit regression 117/117 on Icarus and 117/117 on Verilator:
  the existing 93, eighteen queue/status cases and six boundary cases.
- Existing qualified full/lean native unit safety and covers, including the
  independent status-queue oracle, with their original static interface premises.
- Exact candidate source copies, binaries, compile manifests, XML and logs.

The native flag-decision proof separately passes unbounded PDR and two N15
flag/abort covers under arbitrary static configuration and symbolic interface
traffic. Both old-expression and bad-flag-reset controls now produce actual
reset-reachable FAIL/VCD in 19.964s and 20.024s. Their fixed legal input schedule
and configuration narrow only counterexample search, never positive safety.
The source, raw log and every witness hash were checked before acceptance.
Earlier combined storage-bound research and an old-expression PDR
control timed out; subsequent bounded controls also exceeded their initial
budget. None of those results counts as a pass or a reset-reachable hardware
counterexample. Simulation supplies the concrete legal-wire reproducer.

The maintained runner is `scripts/formal_bs_flag_resolution.py`. The existing
native-unit runner can test this staged directory with
`--rtl-dir build/bs-flag-candidate/src --output build/bs-flag-candidate/formal-unit`.
The staged copy must match the committed candidate patch before any result is
used. It contains the current RX fix plus only the reviewed BITSYNC expression.
Raw output stays in ignored build directories.

Physical area, congestion, timing and electrical behavior remain unmeasured for
this candidate. Official RX GDS 47890149285 contains the old BITSYNC expression;
its green status cannot qualify this patch. The separate capacitance issue in
[the RX layout](PHASE4_RX_OFFICIAL_REVIEW.md) also remains open. Complete the
remaining boundary review before choosing the next hardware qualification.
