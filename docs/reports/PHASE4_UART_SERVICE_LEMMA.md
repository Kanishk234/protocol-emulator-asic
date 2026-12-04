# UART receive-service proof chain

This is a partial Phase 4 result, not completion of the UART L5b gate.
The runner compiles the shipped `programs/uart.trw` and loads its four reflex
instructions into the native `trw_lane` and `trw_alu` RTL, connected through the
native full `trw_fabric`, producers and blocking consumer ports. It checks the expected
initial registers and constants before running formal tools.

## Environment and result

After reset and initialization, the lane runs continuously. HOST_IN has no
traffic. Arbitrary DATA-tagged raw frame words arrive at least nine clocks apart.
The host must consume the previous reply before the next frame arrives; otherwise
its registered HOST_OUT read pulses may stall arbitrarily. SRAM is unused.
The actual compiled U1-to-L0 and L0-to-HOST_OUT selectors are derived from the
generated legal-source tables and initialized before execution.

Under those premises, unbounded ABC PDR proves that the lane services each
arrival before age six and makes its correct DATA byte visible at HOST_OUT for
valid start/stop bits, or reports the raw word tagged ERR for malformed framing.
There is no overlapping outstanding arrival, unexpected output or memory request.
Reachable covers include a second good/bad frame and a host stall of at least
ten clocks followed by a registered read. A scratch subscription accepting DATA
but rejecting ERR fails with a concrete depth-24 SMT trace. This verifies that
host-visible checking depends on the real native subscription masks.

The [full-fabric receipt](phase4_uart_fabric_service.json) binds firmware,
compiler, encodings, RTL and runner inputs. The earlier
[isolated service receipt](phase4_uart_service_lemma.json) is retained as separate
historical local evidence: that simpler lemma used an always-ready output and
also rejected a missing-dequeue firmware mutation. The current composition uses
the stronger full-fabric lemma. No physical host SPI timing proof is claimed.

## Receiver cadence and composition

The native U1 receiver at the compiled 115200-baud configuration passes a
separate unbounded PDR proof: completion intents are at least nine clocks
apart, none occurs during lane initialization, and there
are no overrun causes when its producer is free. Synchronized input values
are arbitrary. The receiver stays selected, with no restart, echo, TX commands
or simultaneous samples. A scratch receiver that publishes every clock is
rejected with a concrete SMT trace. This runner has no fixed-configuration
wire-frame reachability cover.

The source-bound runner `scripts/formal_uart_rx_program.py` reruns the service
and cadence lemmas and the general native RX/producer contract proof and covers.
It checks matching U1 register images and source hashes before writing the
[composition receipt](phase4_uart_receive_composition.json). The reasoning is:

1. With a free producer, native RX defines completion intent. Cadence bounds
   the intent arrivals, including arbitrary malformed input waveforms.
2. The native full fabric and compiled lane accept all raw words with that spacing;
   their producer is free at every arrival.
3. The native RX contract relates the real receiver to its free-producer
   reference: load equals intent AND free; overrun equals reference overrun
   OR blocked intent. Therefore no completion is blocked in this environment.

This is a composition of unbounded lemmas, not a monolithic whole-chip proof.
Both direct combined safety experiments hit the 180-second limit without a
pass or counterexample; their logs remain local and do not count as evidence.
The maintained CI step runs the composition and retains its prerequisite
artifacts. It does not run those inconclusive experiments.

The compiler report leaves L0 service unclassified and promises no finite bound.
The formal bound uses the stronger no-HOST_IN/host-drain-before-next-frame premises and
does not contradict that conservative result. It must not be presented as an
unconditional compiler guarantee.

## Remaining UART obligation

The source-bound proof chain still needs acceptance review and fixed-config
wire-frame reachability/sampling evidence before crediting UART L5b. The native
receiver is included in the cadence lemma; the pad synchronizer and physical host implementation are abstracted at their
documented interfaces. The native full fabric and registered HOST_OUT consumer
are included in the service lemma. Nine-clock token spacing is not a measured baud limit. Simultaneous
TX traffic and a host that misses the drain deadline are outside the proven environment. I2C and SPI
program proofs remain separate; the Phase 4 L5b exit item stays unchecked.

## Reproduce

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_uart_rx_program.py
```

The native proof uses unbounded PDR. The earlier missing-dequeue image uses
depth-16 SMT BMC because the installed ABC witness converter crashed after
finding the expected failure. An ERROR never counts as an accepted fault
control; the successful rerun requires FAIL and an actual VCD counterexample.
