# Native wire/fabric memory-service premises

Cloud [48824481316](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48824481316)
at `78febbf5` passes unbounded k-induction safety (39.625s), completion cover
(53.752s) and actual erase-window/self-publication FAIL/VCD controls
(220.655s/161.314s). The previous ERROR is preserved separately and unaccepted.

The actual native RX/TX, compiled L0, fabric, guard and four-unit pad owners
retain the existing proved cold-L1 reduction. For a matching read, assertions
establish CTRL3009 then DATA1 delivery, no later input before first-byte
completion, monotone native release while producer sequence is unchanged,
and at least48 observer service clocks after direction delivery. New history
and phase-progress relations are assertions, with no extra assumptions or
removed parent oracle. Static/timing/cold premises remain explicit.

Independent review checks source/log/config/status/control/VCD bindings,
actual fabric takes and heads, elapsed time, post-direction input absence,
release transitions, decoded address/ACK/FF byte and exact owner routing.
The finite cover has81 actual direction-to-done clocks (observer age80).
That observation does not replace the unbounded48-clock theorem.
See [proof receipt](phase4_i2c_wire_memory_window.json) and
[independent acceptance](phase4_i2c_wire_memory_window_review.json).

The cold-L1 boundary has not yet been replaced by native L1 here. The separate
40-clock native return theorem must still be connected by checked interface
refinement, including request acceptance, output sequencing/release, SRAM and
grant timing. Matching48 and40 alone is insufficient. Controller ACK/NACK
wire delivery, later reads/writes, warm/repeated transactions, recovery and
compiler-report composition remain open. No Phase4 gate closes; both aggregate
compiler composition flags remain false. This receipt binds RX-only source;
changed-BITSYNC whole-source prerequisites need actual refresh.
