# I2C raw START/address to first ACK command

The compiled guarded-memory target now has an accepted local unbounded
first-address command-availability proof. Raw START and an arbitrary address
byte pass through the two-flop synchronizer, native full U0 RX, native blocking
producer, compiled L0, complete channel fabric and lean U1 guard. A matching
address makes DATA zero available at the U0 TX consumer within nine observer
clocks of the final raw address-bit rise. A nonmatching address produces no
ACK command through the checked prefix endpoint.

This proves a prefix of the actual target. It ends at first command visibility,
before U0 consumes or transmits that ACK. Read data, queued responses, later
SRAM operations, repeated transactions and recovery remain open. Neither compiler
composition flag nor the compound L5b gate is promoted. Phase 4 remains 3/9.

## Premises and abstraction boundaries

The harness loads the actual compiled slots, registers and constants, applies
four quiet reset clocks, then activates static configuration. There is no reset
or reconfiguration during the accepted prefix. START is held for at least 40
internal clocks to finish the guard; each data high/low phase lasts at least
four clocks. Address bits are arbitrary and pauses have no upper bound. The
external driver remains at the final address high phase while availability is
checked; ninth-clock ACK waveform timing is a separate obligation.

U0 TX receives no command before this endpoint. Its idle native state and
absence of RX taint are asserted, not assumed. The actual RX producer's free
signal comes from native fabric release. Native selection uses the U1 guard
level with direct uo7 feedback; the top-level pad-owner mux is not instantiated.
The generator checks the compiled ownership and complete expected topology.

L1 uses the separately proved CTRL-only boundary from the
[prefix composition](PHASE4_PROTOCOL_COMPOSITION.md). Its input-tag/no-SRAM
premise is asserted on the integrated fabric until the first endpoint. No
later DATA delivery or memory-lane behavior is covered by that reduction.

The [EVENT projection lemma](PHASE4_I2C_EVENT_PROJECTION.md) permits removing
only unused EVENT timestamps before storage. The generator checks the sole
subscriber and payload-independent transport. Raw RX DATA/polarity, publication,
producer release and monotone lane release are asserted on the native graph.
Both prerequisite receipts are checked against exact current source inventories
and the same compiled image before launching the solver.

## Accepted evidence

The [source-bound receipt](phase4_i2c_first_address.json) records:

- Safety PASS by unbounded Z3 k-induction, with 32-step base/depth and explicit
  successful-induction marker: 16.230 seconds. Thirty-two is the induction depth,
  not a transaction-count or execution-length limit.
- Three fixed admissible-schedule covers PASS in 47.477 seconds: matching write
  and read at step 123, nonmatching address at step 126. Safety keeps advance
  symbolic and permits arbitrary pauses.
- Three actual reset-reachable BMC FAIL/VCD controls: suppress guard delivery
  (step 20, 12.985 seconds), corrupt RX storage (step 19, 12.504 seconds), and
  remove START dequeue (step 19, 12.366 seconds).

The dequeue control binds its deliberately changed ROM bytes to the changed
fixture, retaining the same service oracle. Its failure is a consumer-release
relationship, not a mismatching ROM assertion. The guard control suppresses the
TX availability path without altering configuration. An earlier stale control
anchor aborted acceptance and produced no result receipt; it is repaired.

Assertions retain compiled ROM values, exact lane/pipeline/producer chronology,
RX framing, guard count/phase and TX cursor bounds. All native observations are
read-only scratch exports; reversing them restores functional source bytes.
Without ROM refinements, induction could invent firmware; without TX idle/cursor
refinements it could start from unreachable native histories. Those induction
witnesses and converter errors were never accepted as chip bugs or proof success.
The corrected pause-aware driver relationship has its own
[proof and old-helper counterexample](PHASE4_I2C_DRIVER_MONITOR.md).

Run `python scripts/formal_i2c_first_address.py` in the project venv with the
formal workflow's pinned CAD Suite appended to PATH. `--bounded` remains an
explicit diagnostic option and cannot establish the unbounded theorem. Raw
outputs stay ignored in `build/formal_i2c_first_address/`. Our separate formal
workflow now runs the accepted default proof; fresh remote CI is pending.

Next: connect this real availability endpoint to native U0 ACK consumption and
wire behavior, then cover subsequent read/data/memory transactions and recovery.
Do not infer a complete target theorem from matching component latencies.
