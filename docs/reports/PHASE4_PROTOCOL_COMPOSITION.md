# Native protocol composition progress

These proofs add real boundaries that the initial isolated lemmas abstracted.
They do not complete the combined L5b exit item.

## SPI payload to MISO

The [SPI composition receipt](phase4_spi_program.json) records unbounded PDR,
completed covers and a concrete wrong-bit counterexample. The actual compiled
SPI target lane receives one arbitrary host byte, with at most one competing RX
EVENT. Its native output consumer hands the token to the native U1 transmitter;
all eight bits are checked at external sample edges. No ideal preloaded byte
is substituted at the lane/transmitter boundary.

Premises: continuously selected target, ready HOST_OUT, no further host/RX
traffic, first external sample at least eight clocks after HOST_IN publishes,
and clock high/low phases at least two clocks. Arbitrary transaction lengths,
selection changes, full routing/owner logic and physical host/pad timing remain
outside this lemma. The compiler report remains conservative; the conditional
formal result does not become an unconditional throughput guarantee.

## I2C START, multicast guard and first ACK

The [I2C prefix receipt](phase4_i2c_guard_service.json) records native compiled
L0/L1 lanes, the full fabric, RX token producer and U1 guard transmitter. Reset
and compiled register values are loaded; ADDR state is reached through the real
START event rather than assumed. A symbolic address token follows 40 clocks
later. A0/A1 produce the first ACK DATA at U0.tx within six clocks of RX
publication; other addresses produce no ACK. The guard has toggled and returned
selected before ACK, and no SRAM access is required in this prefix.

The native proof and read/write/nonmatch covers pass. Filtering out the guard's
CTRL subscription produces a concrete counterexample to the guard-history
assertion. This guards against replacing the dynamic guard with a constant
selected signal. The separate ACK setup/hold transmitter proof is retained.

An arbitrary event-gap version hit the 180-second limit without a pass or a
counterexample. It is explicitly **not accepted**. Its output stays in ignored
build diagnostics. The maintained runner exposes this diagnostic separately with
`--arbitrary-gap`; the accepted receipt has `arbitrary_gap: false`.

This is still a prefix lemma. Native wire RX timing, arbitrary START/address gaps,
U0 ACK waveform composition, subsequent reads/writes, memory service and recovery
need the remaining proof work. Adding isolated bounds informally is insufficient.
The fixed-prefix diagnostic is local evidence and is not yet a maintained CI gate.

## Memory-lane delimiter handling

The [delimiter receipt](phase4_i2c_delimiter_service.json) records an unbounded
proof over the actual compiled L1 lane and native channel boundary. START/STOP
CTRL tokens are consumed on the same available EVAL clock, including while a
routine is busy or an output is blocked. Covers reach both delimiter values and
busy/backpressured states. Clearing the compiled dequeue bit in a scratch image
produces a concrete failure. This establishes a local consumption property; it
does not establish SRAM contents, full-fabric delivery or a wire ACK deadline.

## Manual extensions and runtime limits

A two-byte SPI scratch experiment passed unbounded safety, all 16 sample-bit
checks, both completion covers and a wrong-bit control. The maintained runner now exposes `--words 2`,
with generator checks for the 16-bit input/sample count and 100-step cover
window. Its prepared safety AIG matches the successful scratch model exactly,
but repeated complete wrapper runs hit the 180-second limit. The default
one-byte proof, covers and control pass again. Two-byte execution stays manual
and does not count as a completed maintained CI gate.

An I2C arbitrary-gap scratch experiment with extra proved waiting-state
invariants passed safety, covers and its missing-guard control. Maintained
reruns exceeded the tool budget, including one longer diagnostic. The proposed
wait-state extension remains in ignored local build output; the maintained
fixed-prefix runner and accepted receipt are retained unchanged. No new full
wire-level I2C or arbitrary-transaction claim follows from this experiment.
