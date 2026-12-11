# Native I2C queued read ACK and NACK component

Cloud run [48722024561](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48722024561)
at `7fb58155` passes unbounded-time safety for the specified cold two-read
sequence through the actual compiled L1. No RTL or physical setting changed.

The input head can hold a read ACK while the native routine is busy or its
output is blocked. It advances only on actual native consumption. The lane
publishes two FF responses, performs fourteen ordered SRAM accesses across
two `advance_read` calls, and consumes NACK to return to M_IDLE. Final pointer
is 2, next cache is FF, routine PC is 304, flags are zero and no instruction
is pending. Both held and released final-output covers require a genuinely
queued ACK while the routine is busy.

Results: ABC PDR safety **59.243 s**; both Z3 covers **141.887 s**; corrupt SRAM
return and wrong increment controls produce actual FAIL/VCD in **7.131 s**
and **67.921 s**. Independent review checks request/return ordering, both
actual response sequence changes and payloads, busy-time queueing and the
NACK endpoint. Fifteen checker tests reject missing, corrupt and unfinished
traces, including native input advancement without consumption. The parser
observes only used O0 payload bits and I1 take, preserving unknowns in used bits.

Premises remain explicit: cold initialized compiled firmware, supplied
CTRL/read/ACK/NACK tokens at arbitrary publication gaps, monotone output
release, read-only initial FF SRAM with one-clock returns and four-clock grants.
There is no fairness or completion-deadline claim. The two covers observe
native routine returns at 31/32 clocks after accepted requests; those are
finite observations, not worst-case bounds. A separate deadline proof is being
prepared. This is not unrestricted repeated transactions, arbitrary memory
contents, actual wire/fabric ACK delivery, writes, recovery or complete L5b.

The [raw solver receipt](phase4_i2c_read_followup.json) retains its original
`independent_review_pending` marker. The separate
[source-bound acceptance review](phase4_i2c_read_followup_review.json) records
completed independent review; the raw receipt was not rewritten. Raw logs and
VCDs remain ignored locally and retained in the cloud artifact. Both aggregate
compiler-composition flags and the Phase 4 L5b exit item remain open.
