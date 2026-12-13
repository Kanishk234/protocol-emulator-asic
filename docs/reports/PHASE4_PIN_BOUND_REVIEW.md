# Native pin bound review

The lean component toggle review is complete within the recorded baseline and
directed-campaign scope. All original1395 zero directions are accounted for:
580 newly exercised and815 source/fixture/proof explanations. The full pin unit
had97 unresolved directions at this bound-review checkpoint. Subsequent
[BITSYNC traffic](PHASE4_BS_REMAINING.md) exercises72, and the
[native retained-state proof](PHASE4_BS_RETAINED_STATE.md) explains six more,
leaving19. Chip aggregate1375 and the wider protocol matrix remain open.
Phase4 stays3/9. No raw counters or denominators change.

## Native RX state proof

[Cloud49042540358](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49042540358)
passes unbounded ABC PDR in0.867s, two covers in0.866s, and actual bad-reset and
retained-completed-word mutations FAIL with VCDs in0.566/0.565s. The
[independent acceptance](phase4_rx_framing_acceptance_49042540358.json) regenerates
every native input, compares all functional text, task configuration, snapshots,
actual logs/statuses and control witnesses. A tampered native graph is rejected
even when its input/source receipts remain unchanged.

The theorem uses arbitrary static RX configuration and arbitrary pad levels,
events, sample requests, selection, echo, SETN values, restarts and producer
backpressure after reset. Actual native logic clamps all lengths to1..16.
Retained count stays below the active length; retained word bits above its
count are zero. Therefore fc[4], fw[15] and their event-reset base expressions
are always zero. The sixteen-bit result is emitted combinationally and the
retained frame clears on completion; this does not exclude receiving bit15.
Covers reach fc15 and a load at len16; the latter may be an EVENT, so it is
not claimed as an independently decoded sixteen-bit DATA witness.

## Exact coverage derivations

The [bound review](phase4_pin_bound_review_49041973647.json) reproduces the
entire accepted pending/directive/baseline chain and the native framing
acceptance. It checks exact source/instance/page/bit/direction identities.
Configuration writes assert restart and clear the retained frame before the
next static configuration epoch; checked cfg/unit/fixture wiring binds this
reasoning. No inferred chip or wildcard instance credit is transferred.

- Eight RX zero directions per pin component follow the native framing proof.
- Six full-pin directions are explicit25-bit zero extensions of24-bit values.
- One lean pl_zero falling direction follows the already accepted native
  pt=0 and ps=0 reset-qualified proof plus its exact Boolean expression.

These23 component explanations are not new exercised transitions. Source and
proof explanations remain separate from hits. This is not complete I2C,
whole-chip proof, full-pin/chip coverage closure, or closure of the matrix.
