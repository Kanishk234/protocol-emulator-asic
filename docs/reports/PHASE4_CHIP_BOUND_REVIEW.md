# Exact chip aggregate bound review

The [host padding review](phase4_chip_padding_review.json) accounts for
108 additional directions in the native chip counters. Each of nine port
status words has six high bits tied to zero. Both directions of each bit
remain zero in baseline 48892549945 and directed run 48939293933. The reviewer
checks exact native identities, source hashes and prior explanations.
The 3,800 original zeros now comprise 1,565 exercised, 976 explained
and 1,259 unresolved. Run `python scripts/ci/phase4_chip_padding_review.py`
with the retained artifacts to reproduce the review.

## Earlier evidence

The [source-bound review](phase4_chip_bound_review_48892549945.json) accounts
for71 additional zero directions in the exact native chip aggregate. A later
exact-instance retained-BITSYNC theorem review accounts for six more. Original
chip zeros3800 now reconcile as1565 exercised,866 source/proof explanations
and1369 unresolved. There are zero new exercised hits and no counter rewrite.
Full-pin97, lean-pin0 and wider protocol matrix retain their separate scope.
Phase4 remains3/9.

The review reruns the accepted fresh chip campaign/source/tool/XML/artifact
bindings and native disabled-state proof, reproducing the original1446
unresolved inventory. It regenerates and independently recovers the accepted
unbounded RX framing proof, covers and actual fault controls. Candidate source
identities and parameter/cache/FRAC/reset/config wiring are checked before
classification.

| Additional explanation | Directions |
|---|---:|
| Explicit zero extensions |6|
| Constant status encodings |28|
| Proved retained ordinary-RX framing bounds |8|
| Ordinary RX tag zero bits |6|
| Lean masked-carrier state after reset |2|
| Proved pt/ps zero implies lean pl_zero remains one |1|
| Unsigned cursor-subtract constant-one high bits |10|
| Boolean diagnostics |8|
| Lean ordinary/no-BITSYNC merged tag bit |2|

Exact source/parameter aliases are allowlisted. Universal ordinary-RX bounds
apply to the shared native RX aggregate because every actual RX instance uses
the checked FRAC8/reset/config interface and the theorem allows arbitrary
static RX configuration and arbitrary events/samples/SETN/backpressure. Config
writes reset the frame before its next configuration epoch; combinational
base frames select only retained state or zero.

Every shared native record is counted once. No per-instance hit is inferred,
no component traffic is imported, and no wildcard group is expanded. Observed
chip counters contradicting a proposed invariant are rejected. Regression
checks preserve full/lean differences: full-unit merged ERR tags remain
dynamic, full PULSE pl_zero is not marked constant, q_sub rising directions
are excluded, ordinary RX bit14 remains dynamic, and unreviewed pages or
individual-unit expansions are rejected.

This is a scoped gap explanation, not additional traffic, whole-chip proof,
full protocol conformance or closure of the coverage/matrix exit gate.

The supplemental [U0 BITSYNC mapping receipt](phase4_chip_bs_bound_review_48892549945.json)
matches only the exact U0 `trw_pin_bs` instance and checks its qualified
FULL/cache/config/reset wiring against the retained-state proof. It maps the
two `w[15]`, two `wn[4]`, and two `q_clash` directions. It rechecks both raw
baseline and directed counters are zero; it transfers no component hits and
does not broaden the theorem to the whole chip.
