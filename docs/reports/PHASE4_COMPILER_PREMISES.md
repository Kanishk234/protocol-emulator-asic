# Compiler and native-proof timing premises

The [audit receipt](phase4_compiler_premise_audit.json) regenerates the compiler
queries, checks native evidence/source hashes and compares timing endpoints.
It does not complete L5b.

| Isolated query | Compiler | Native bound | Qualification |
|---|---:|---:|---|
| Address ACK | 4 clocks; 16 value/flag cases | 4 clocks | Reset/prefix native states are a subset of compiler-enumerated initial flags |
| Write ACK | 2 clocks; 1,024 value/flag cases | 2 clocks | Transfer-state/write-direction entry is supplied by the query and established only for the native checked prefix |

Both bounds start with the token visible at an eligible EVAL and end at response
token visibility. They do not include wire RX, arbitrary incoming traffic,
output backpressure, selection or later memory service. Compiler linked budgets
remain conditional and retain `entry_premises_proven: false`.

The full-fabric first-address proof has a conservative six-clock bound from RX
publication to U0.tx availability. With an assumed three-clock wire-to-RX path,
the transmitter command window needs nine clocks. The original eight-clock
window is insufficient for that conservative composition. A new native proof
covers nine and retains the original setup/hold gates for both declared profiles.
The audit rejects mismatched profiles, missing fault witnesses and optimistic
promotion of lane bounds into whole-protocol claims.

The [native receive-side lemma](PHASE4_I2C_WIRE_RX.md) now proves the three-clock
observer number and 8/1 framing under continuous selection, no TX commands and
immediate producer drain. The audit requires unbounded safety, both complete
transfer covers and all three actual fault counterexamples. It checks that the
fixed witness schedule is absent from the safety configuration.

The [combined ACK/RX lemma](PHASE4_I2C_ACK_RX.md) also checks native response
transmission and self-echo suppression for independently delivered commands in
the conservative 3–9-clock window. The audit requires unbounded induction,
both full-transfer covers, unchanged native functional text and both actual
fault counterexamples. A narrowed window or cover restriction in safety fails
the audit; seven additional tests exercise its acceptance and rejection rules.

This does not establish the premises for the full target. Remaining tasks are
to connect guard/U0 selection, producer release and actual lane/fabric delivery,
then handle read-data transmission, later read/write and recovery behavior.
No WNS, analog pad timing or full transaction guarantee follows from matching
these digital clock counts; `native_wire_rx_composed` remains false.
