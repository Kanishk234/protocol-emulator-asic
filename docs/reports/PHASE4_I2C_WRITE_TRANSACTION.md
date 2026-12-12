# Native cold write transaction research

The new `scripts/formal_i2c_write_transaction.py` continues the actual compiled
L0/L1, full fabric, native U0 RX/TX, synchronizers, guard and pad-owner mux through
START/addressA0, pointer07, dataA5, three target ACKs and STOP. No supplied L1
output or consumer take remains. The literal compiled SRAM image has one mutable
data word: address39, initiallyFF. The actual L1 write bus updates that word;
there is no supplied write response. The real compiled store routine wraps the
pointer from7 to0 within its eight-byte page and prefetches address32.

This is research on the already-qualified combined RX/BITSYNC hardware. Its
input guard requires unchanged EVENT projection inputs and strict physical
qualification before fresh solver work. It does not transfer an RX-only proof.
The SRAM service uses the same native lane grant phase and one-clock literal
memory interface as the direct read harness; this is not a whole-chip SRAM
arbiter or analog timing proof.

## Local debug checkpoint

A single fixed-advance Icarus replay reaches all final assertions at clock549:
16 actual native SRAM operations, exactly one write of00A5 to39, final pointer0,
cacheFF, RPC299, both lanes idle, all input ports drained, STOP delivered to
L1 and guard, pads released. No assertion errors occur. This is a finite debug
trace, not formal acceptance or a general write theorem. Raw ignored files are
in `build/formal_i2c_write_transaction/debug-source/` in the consolidated checkout.

Three separate debug mutations each trigger real assertion failures:

- Corrupt the native lane's write bus by XOR1.
- Change native TX ACK command bits only after the address endpoint.
- Block actual L1 STOP delivery while leaving other native inputs enabled.

The separate cloud workflow runs witness,650-clock reset BMC, symbolic-pause
induction and all three actual FAIL/VCD controls, retaining source-bound
snapshots. Results require independent wire/SRAM/STOP decoding and full input/
control review before acceptance. Solver PASS is not yet recorded here.

## Scope and remaining work

Fixed address/pointer/data and initial FF; static configuration/owners, no reset
inside accepted traffic. Original digital START/address schedule is retained;
new data half-phases are at least8 clocks, last-bit highs13 clocks, final idle96
clocks. Safety allows longer pauses; cover/BMC use fixed advance. Prior prefix
assertions stop at their original endpoint. Only the earlier global read-only
SRAM oracle is replaced by the exact one-store contract required for a write.
No new assumptions are added.

Broader payloads, additional writes, warm/repeated START, error recovery, generic
reads and compiler reconciliation remain open. No Phase4 gate is closed by this
local debug case, and the full I2C compiler-composition flags remain false.

## First cloud witness independently reviewed

Run49005430154 on e7e81178 has its complete transaction cover PASS and an
independently accepted wire/SRAM/STOP witness. The new reviewer regenerates
all instrumented native primitives and compiled images exactly, checks every
recorded source against its Git object, checks raw task snapshots/status/logs/
VCD hashes, decodes all native pads and producer/consumer deliveries, and rejects
eight corrupted trace variants. Read phase4_i2c_write_transaction_finite_49005430154.json.
It directly counts actual RX publications; an unused observer RX counter was
optimized away in the cover and is not used as a substitute for wire evidence.

The initial induction fails with an invented pre-pointer counter history; it is
not accepted. Added asserted prefix/count/STOP/terminal history, with no new
assumptions or weakened oracles. Local debug still passes; fresh proof results
are pending. The650-clock BMC and three formal controls from the first run were
still in progress at the last check. The receipt currently accepts the finite
cover only, not bounded safety, controls or unbounded writes.

## Matching650-clock reset BMC accepted

The diagnostic stage of49005430154 now PASSes. Independent review verifies its
exact source inventory equals the accepted witness, all raw snapshots/status/
log hashes match, task mode is BMC/depth650 with the fixed admissible schedule,
and assumptions/assertions are checked through step649 without unsatisfiable
premises. The source-bound receipt now includes bounded_safety. This extends
the accepted finite witness with bounded safety on that same e7e81178 graph;
it does not transfer the result to later assertion revisions or arbitrary
pauses/transactions. Actual formal controls are still pending, and unbounded
write acceptance remains open.

## All three actual write controls independently accepted

Controls49005430154 have now completed. Independent review checks actual
FAIL/VCD records for corrupt native write data, wrong post-address ACK command
and blocked native STOP delivery. Each raw source differs from its matching
650-clock passing baseline by exactly the intended single mutation, with every
other native/generated file and task setting unchanged. The same historical
source-bound receipt now records all three controls. Eight separate corrupted
trace variants are also rejected by the evidence decoder. The package accepts
this finite cold write and bounded safety, not an unbounded/generic write proof.
