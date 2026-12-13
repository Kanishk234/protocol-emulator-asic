# Native BITSYNC retained-word and queue bounds

[Cloud49071933968](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49071933968)
passes native unbounded ABC PDR safety in2.270s, both covers in12.493s,
and actual bad-reset/retained-word mutations FAIL with VCDs in3.272/3.622s.
The [independent acceptance](phase4_bs_retained_acceptance_49071933968.json)
regenerates exact native functional text, configuration, all task snapshots,
logs/statuses, two cover traces and both actual semantic fault controls.
A changed native snapshot cannot reuse unchanged source receipts.

The theorem checks the actual native BITSYNC module with both qualified cache
parameters enabled. All configuration fields are arbitrary but static, with
coherent cached sample_delta and idle settings. Pads/previous pad levels,
TX commands, producer backpressure, activity/live and restart are arbitrary
per clock. Initial reset is real; no word/count invariant is assumed.

It proves the configured receive word length is1..16, retained count is below
that length, retained bits above the count are zero, and queued TX load/dequeue
are mutually exclusive. Therefore retained w[15], wn[4] and q_clash remain0.
The covers reach count15 and an actual sixteen-bit DATA publication with
output bit15 set. This distinguishes retained state from the complete emitted
word; w1[15] and wn1[4] are dynamic and are not classified as constant.

The [exact component mapping](phase4_bs_bound_review_49071933968.json)
reproduces the entire preceding accepted coverage chain, checks native source
identity, full/cache parameters, actual BS instance wiring, static configuration
and restart epochs. It explains six remaining full-pin directions:25->19.
These are proof explanations, zero new exercised hits. Full totals are now
1393 exercised +61 explained +19 unresolved =1473 original zero directions.
Raw counters/denominators stay intact; no chip/per-instance credit transfers.

The remaining19 directions concern dynamic/collision status paths and carrier
timer state. This component theorem is not complete I2C, protocol conformance,
whole-chip formal verification or closure of the coverage/matrix gate.
Phase4 remains3/9; qualified RTL and physical configuration are unchanged.
