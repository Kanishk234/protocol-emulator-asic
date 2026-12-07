# I2C target EVENT timestamp projection

The exact compiled guarded-memory target L0 has a native relational proof that
zeroing only I0 EVENT timestamp bits 14:0 leaves its observable behavior unchanged.
EVENT polarity and every DATA, CTRL and ERR bit remain unchanged. This is a
proof simplification prerequisite, not a completed wire/ACK or L5b theorem.

Two copies of the native lane load the same slots, constants and initial
registers. Corresponding availability, input heads, output release, time, SRAM
responses and RUN pauses are shared. The second copy projects only the EVENT
timestamp. The proof compares input takes, output valid/sequence/load/tokens,
registers, state, flags, PEND and memory requests. It does not equate the private
operand latch, which may legitimately contain different unused timestamps.

Output release may be delayed arbitrarily, but cannot be revoked before the
producer sequence changes. That is the static native blocking-fabric contract,
not an always-ready sink. An initial experiment with arbitrary revocation failed
the native `load_full` assertion: a release disappeared after EVAL reserved the
output and before EXEC loaded it. A real Z3 BMC trace confirms the invalid
environment; the native assertion remains enabled. Reconfiguration and reset
during accepted service are outside this release premise.

The [source-bound receipt](phase4_i2c_event_projection.json) records unbounded
ABC PDR safety passing in 14.054 seconds, both EVENT-polarity covers at step 7,
and actual counterexamples for losing EVENT polarity or erasing DATA payloads.
The cover run takes 9.187 seconds; the two controls take 12.766/14.582 seconds.
All inputs remain symbolic within the stated interface premises.

This permits a documented projection at the lane boundary. Moving it across
the RX producer/fabric additionally requires checking that producer admission,
sequence and release are payload-independent, port acceptance uses only tags,
and no other configured U0.rx subscriber observes timestamps. Those transport
conditions and the raw RX data/polarity observations must remain explicit in
the integrated proof. No counter or native functional RTL is modified.

Reproduce with the project venv and pinned CAD Suite appended to PATH:

```sh
python scripts/formal_i2c_event_projection.py
```

Raw outputs remain under `build/formal_i2c_event_projection/`. The combined
first-address integration is still an unaccepted solver experiment; later
memory/read transactions and recovery remain open. Phase 4 stays 3/9.
