# I2C sampled-pad receive lemma

This checks native synchronization, pin selection, the full U0 pin unit and its
producer register using the compiled `i2c_target_eeprom_guard.trw` configuration.
The unit parameters match the current top-level instance. It proves a receive-
side prerequisite; it does not complete the memory target's L5b requirement.

An independent monitor starts at the raw sampled SDA/SCL inputs. It detects
START/STOP and assembles two arbitrary eight-bit words with an intervening and
following one-bit ACK sample. The native producer must expose the corresponding
token at the observer edge three clocks later, with no extra or missing token.
DATA bits and EVENT polarity are checked; EVENT timestamps are not checked.

The safety proof permits arbitrary pauses between input transitions. Each high
or low phase lasts at least four sampled clocks; SDA data changes at falling
SCL. The covers and fault controls use the fastest allowed schedule. That
restriction is absent from the unbounded safety task. Two covers finish a
complete START/two-word/STOP sequence with distinct payloads. Deliberate wrong
bit order, missing 8/1 framing alternation and corrupted producer data must each
produce an actual counterexample.

The proof assumes continuous selection, no TX commands or restart, and an
immediately drained producer. It does not model analog pad behavior. Guard
selection, TX echo/framing commands, output backpressure, memory operations and
recovery must still be connected to the other program lemmas. Comparing the
three-clock observer number to the compiler does not discharge those premises.

Run with the project venv and CAD Suite on PATH:

```sh
python scripts/formal_i2c_wire_rx.py
python scripts/ci/phase4_compiler_premises.py
```

The [accepted receipt](phase4_i2c_wire_rx.json) records source hashes, safety and
cover results, witness hashes and fault controls. Final local safety passes in
97.732 seconds; both covers pass at step 170 in 5.911 seconds. The three fault
controls each fail with a counterexample in under four seconds. Artifacts stay
under `build/formal_i2c_wire_rx`; logs are not committed.

The later [ACK/RX composition](PHASE4_I2C_ACK_RX.md) removes the no-TX restriction
for two supplied single-bit responses. Selection, drain and command-delivery
premises remain; it does not extend this report to complete memory transactions.
