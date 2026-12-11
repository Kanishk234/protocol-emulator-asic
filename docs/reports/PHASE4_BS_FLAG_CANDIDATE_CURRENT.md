# Maximum-run BITSYNC flag candidate — December 10, 2026

Inspection of the older `fix/rx-event-phase-reset` branch found a confirmed
P27 defect and fix that are absent from current main. The restored native
regression passes STUFF_N 7/14 but fails 15 in both bit orders on both native
simulators using today's RX
candidate sources. The pending flag/abort bit and saturated run count can
cause another stuffing decision before the pending decision resolves.

An isolated current-source candidate adds `!f6` to `s_due`; no qualified
source is changed. Its full pin suite passes 78 test functions on each of
Icarus and Verilator, including six flag-width cases. The restored formal
check passes unbounded pending-decision safety and flag/abort covers under
static configuration/reset premises. Original-decision and bad-word-reset
controls both produce actual FAIL/VCD.

The [one-expression patch](patches/bs_flag_max_run.patch),
[native evidence](phase4_bs_flag_candidate_current.json) and
[component proof](phase4_bs_flag_resolution_candidate.json) bind to these
new runs. The regression and proof came from remote commit
`4e49ce4c1a180aed19b08ae3821b48905dabd68c`; old run results were not reused.

This candidate is not adopted in `src/`. The active cloud GDS run measures
the RX fix alone, preserving one hardware change per hardening. BITSYNC
adoption, affected checks and separate physical qualification remain pending.
The theorem is not an unrestricted legal-wire proof, and the six functional
cases do not close the full recovery/error/abort matrix or coverage gate.
