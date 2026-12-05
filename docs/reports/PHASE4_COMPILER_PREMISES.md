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

The remaining tasks are to prove the native wire-RX publication/framing premise,
connect U0 selection and subsequent queued commands, and handle later read/write
and recovery behavior. No WNS, analog pad timing or full transaction guarantee
is inferred from these digital clock counts.
