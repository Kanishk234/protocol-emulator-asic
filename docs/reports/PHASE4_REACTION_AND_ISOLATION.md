# Reaction and isolation: local Phase 4 proofs

These checks use the qualified RTL without changing hardware. D-199 and D-200
state the environmental premises. Receipts below bind each result to its exact
sources. Local success does not establish CI success on a freeze commit.

## Seven-clock reaction

The [reaction receipt](phase4_reaction.json) records a 16-step bounded check,
an unbounded ABC PDR proof and reachable covers for each edge polarity. The
fixture includes the native pad synchronizer, full fabric, lane, RX/TX pin
units and four-unit pad-owner mux. An arbitrary one of the twelve reflex slots
contains the enabled EVENT-to-immediate-LEVEL response. The other slots are
disabled, making this the highest-priority ready reflex. Both the first and last
slot have completed covers for each polarity.

The output begins at the opposite level, so an already-correct output cannot
satisfy the response check. The intended level and output enable must be present
by seven clocks after the external input edge. The transmitter is idle, enabled,
selected and continuously available; there is no competing command, scheduled
response or reconfiguration. No universal bound for arbitrary firmware is claimed.
A deliberately scheduled 100-clock LEVEL response fails the same bound with a
concrete trace for each polarity, as D-200 requires.

## Lane isolation at explicit shared boundaries

The [isolation receipt](phase4_lane_isolation.json) compares two native lanes
with arbitrary identical slot images, constants and host controls. Their own
channel inputs, output acknowledgements, memory responses and time inputs match.
The comparison covers registers, state, flags, pending flags, output tokens and
sequence/valid state, input takes and memory requests. Unused memory address/data
are masked when there is no request. The observation is 146 bits.

The unbounded SMT induction proof also checks equality of every native
nonblocking-assigned register exposed in a scratch copy, plus native pipeline
invariants. These are assertions, not premises of that proof. The separate
16-step bounded check uses this independently proved state equality as an
invariant to accelerate the solver. The reachable cover demonstrates an actual
output while abstract irrelevant peer activity differs.

Three negative controls remove one shared-boundary equality at a time. Different
channel input, output acknowledgement and SRAM response each produce a concrete
counterexample. The memory control uses a valid CALL with different entry-table
responses, demonstrating why equal shared-memory results are a necessary premise.
These are expected failures of stronger isolation claims, not chip failures.
The proof does not promise memory protection or independence from real shared
SRAM/backpressure changes.

The combined F-SCHED-3/F-ISO-1 phase item is accepted under D-199/D-200.
Formal run [47422478258](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47422478258)
passes both the new Phase 4 proofs and the native fabric/rotation steps.
Downloaded reaction/isolation receipts match current source hashes, and every
reported log and witness hash matches a downloaded artifact. The
[review receipt](phase4_reaction_isolation_acceptance.json) records the evidence.
The independent fabric-boundary proof and retained shared-path counterexamples
also match current sources. This closes the specified conditional gate; it
does not establish unconditional latency, memory protection or whole-chip
noninterference. Freeze-revision CI remains a separate exit item.

## Reproduce

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_pin_reaction.py
python scripts/formal_lane_isolation.py
```

Detailed logs and witnesses stay in ignored `build/` directories and CI artifacts.
