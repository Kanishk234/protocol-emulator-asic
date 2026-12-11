# Native first-read NACK completion

Cloud [48871812591](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48871812591)
at `4b6ec022` passes unbounded ABC PDR16.906s, four covers16.754s and actual
corrupt-return/blocked-NACK-take FAIL controls4.774s/130.784s.
Independent review checks three native input takes, exactly seven ordered SRAM
reads and one FF reply, actual M_IDLE/pointer1/cacheFF/returned RPC304 endpoint,
and immediate ready NACK admission for held/released output alternatives.
It distinguishes actual busy-queued from late idle-ready arrivals and checks
source-bound cover sampling rather than trusting marker bits alone.

[Solver receipt](phase4_i2c_first_nack.json) and
[independent review](phase4_i2c_first_nack_review.json) bind actual native data,
configuration/status/logs and VCD observations. Observation-only keep attributes
retain the three signals missing in the earlier passing solver attempt; that
older attempt remains unaccepted.14 reviewer tests reject extra accesses/replies,
wrong NACK/data/state/pointer and stalled/missing takes.833 helpers pass overall.

Premises remain cold compiled L1, supplied CTRL/read/NACK inputs with arbitrary
gaps/unavailable heads, read-only initial SRAM, one-clock returns/four-clock
grants and monotone release. There is no new assumption or hardware change.
This is a native component theorem, not actual wire delivery or whole I2C.
Controller-wire and actual-L1/service-window integration are distinct checks;
subsequent/warm/write/recovery/compiler composition remains open. No gate ticked.
