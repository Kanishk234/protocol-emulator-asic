# Native I2C ACK transmission and receive framing

This composes native U0 TX and RX through digital open-drain SDA feedback. Two
arbitrary incoming bytes each receive a supplied one-bit ACK or NACK response.
Response-command arrival times are independently chosen within 3–9 clocks of
each byte-ending raw SCL rise. The target configuration and unit parameters
come from the maintained firmware and top-level instance.

The proof checks correct byte publication, suppression of the target's own ACK
samples, preserved 8/1 framing, correct drive during ACK-high, and no extra or
missing EVENT/DATA tokens. EVENT polarity is checked; timestamps are not.

Safety allows arbitrary pauses. All high/low phases are at least four clocks;
the byte-ending high phase is at least thirteen to admit response delivery.
This broader clock family includes the slower declared protocol profiles.
Their specific setup/hold requirements remain checked by the separate
[ACK command-window proof](phase4_i2c_ack_command_window.json).

The [source-bound receipt](phase4_i2c_ack_rx.json) records unbounded k-induction,
two complete transfer covers and two semantic fault controls. Both covers use
the latest allowed delivery for both responses. Publishing self-echo ACK bits
or suppressing physical ACK drive must each produce a reset-reachable
counterexample. Fixed schedules apply only to covers and fault witnesses.

The final local run passes safety in 2.915 seconds and both covers at step 190
in 8.254 seconds. The two fault controls fail as expected in 5.385 and 5.236
seconds, each with a reset-reachable witness.

Initial PDR attempts exceeded the local budget. Induction identified unreachable
monitor states: accumulated data wider than the observed bit count, stale TX
state and missing queue/phase relationships. Those relationships are now
assertions included in the proof, not assumptions. A 24-step base case plus
successful induction establishes safety for arbitrarily long runs; this is
not a 24-clock-only result.

Proof copies expose native state through read-only observation ports. Removing
those exports restores each RX/TX/unit file byte for byte. No functional RTL,
physical input or official workflow changed.

Continuous selection, immediate producer drain and timely supplied commands
remain premises. Lane/fabric delivery, guard selection, SRAM service, read-data
transmission and recovery are not established here. This advances the I2C
composition work without closing the full L5b or Phase 4 gate.

Reproduce with the project venv and CAD Suite on PATH:

```sh
python scripts/formal_i2c_ack_rx.py
```

Raw artifacts stay in `build/formal_i2c_ack_rx`. The separate formal workflow
runs this before the compiler-premise audit and uploads its proof artifacts.
