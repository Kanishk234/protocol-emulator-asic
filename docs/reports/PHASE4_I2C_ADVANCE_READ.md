# Native I2C memory-lane first cache advance

The actual compiled L1 now has an unbounded cold-read component proof through
`advance_read`, rather than stopping before SRAM access. Native lane and ALU
functional text are unchanged. Exact compiled slots/registers/constants and
the compiled SRAM image are used. The SRAM environment returns the requested
read one clock later; grants follow the real one-per-four-clock cadence.

ABCPDR safety passes in 18.817 seconds. Two completion covers pass in 11.019
seconds, including held and released output. Independent VCD review checks all
seven request/return pairs:

| Address | Returned word |
|---|---|
| 2 | 299 |
| 299 | 0x0841 |
| 300 | 0x88FF |
| 301 | 0x1802 |
| 302 | 0xC420 |
| 33 | 0x00FF |
| 303 | 0xF100 |

The final pointer is 1, next cache is 0xFF, state is M_WAIT, flags are zero,
routine PC is 304 and no routine instruction is pending. Safety checks ordered
addresses, no SRAM writes, prefix output correspondence and the final native
register/return state. Corrupting SRAM returns or the compiled increment
produces actual FAIL/VCD in 7.096/8.512 seconds. Eleven acceptance-helper tests
reject incomplete, corrupt, wrong-grant and wrong-endpoint observations.

Premises: cold initialized L1; one CTRL3009 followed by read direction, with
arbitrary publication gaps; no subsequent input tokens; monotone output release;
compiled read-only SRAM with one-clock responses and four-clock grant rotation.
Time input data is symbolic. There is no bounded completion or fairness claim:
the covers establish reachable endpoints, and safety is unbounded.

This does not connect actual fabric delivery or prove later controller
ACK/NACK, queued replies, later transactions, writes, contention or recovery.
Both aggregate compiler-composition flags remain false. L5b stays open.

The first experimental harness allowed arbitrary consecutive grants. ABC
reported a counterexample but its witness converter errored; this was not
accepted as a proof or decoded failure. A separate Z3 BMC produced a real
17-step assertion failure showing the repeated request. The harness was
corrected to the documented SRAM rotation interface, preserving the access
oracle; those raw diagnostic sources/traces remain ignored. No hardware change
was made from that out-of-contract counterexample.

Source-bound evidence: [proof receipt](phase4_i2c_advance_read.json) and
[independent cover review](phase4_i2c_advance_read_review.json). Our separate
formal workflow runs the proof and reviewer and retains raw artifacts.


The compiler-premise audit now requires this proof and its independently
reviewed cover endpoints as a separate component prerequisite. Both aggregate
composition flags remain false. Nine additional audit tests check acceptance and reject mismatched
hashes/sources, bounded evidence, absent controls/covers and incorrect endpoints;
there are twenty focused tests across trace decoding and audit acceptance.
The audit can read current-source cloud prerequisites through `--component-root`,
without rewriting old local build output.
