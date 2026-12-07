# Conditional first wire-ACK composition

Unbounded induction now connects raw START/address through native synchronized
U0 RX, compiled L0/full fabric/native guard, a proved cold-L1 first-response
boundary, native U0 TX and digital open-drain SDA feedback through the first
wire ACK's setup, high-phase hold and release. Matching reads also queue the
initial cached DATA70FF. The target's own ACK is not republished by RX.

The [receipt](phase4_i2c_first_ack_release.json) binds 73 source/dependency inputs,
compiled image and all proof/cover/control logs and traces. Safety passes in
30.075 s; matching write/read and nonmatching covers pass in 64.068 s at step
140. Suppressed ACK, publication of own ACK and corrupted native OR forwarding
each produce actual FAIL/VCD (122.262/156.972/82.702 s). All source and artifact
hashes were independently rechecked. The earlier induction-only error is
preserved separately; it is not accepted as a reset-reachable chip defect.

[Independent cover decoding](phase4_i2c_first_ack_release_wire_review.json)
checks every wire sample and native command/release observation using the
maintained decoder. A0 and A1 receive ACK=0; nonmatching 01 receives NACK=1.
Matching command sequences are DATA0 and, for read, DATA70FF. Native RX publishes
two tokens for matching cases and three for nonmatching (including NACK),
confirming suppression of own ACK. It checks phase lengths, SDA setup/hold/
release and real consumer sequence/producer release. These finite decoded
covers supplement the separate unbounded safety proof.

## Premises and boundary

- Actual compiled guarded target L0 image and initial cached FF response.
- Static configuration and owners, no reset during the accepted prefix.
- START hold at least 40 internal clocks; data high/low at least four; final
  address high at least thirteen. Safety permits arbitrary longer pauses.
- Cold L1 is reduced using its independent native interface theorem. All its
  input/delivery premises are asserted on real fabric; later output traffic
  remains unrestricted. It is not assumed permanently silent.
- Native guard feedback is direct; the complete chip pad-owner mux is absent.
- Digital sampled timing and drained/prefix-specific release conditions only;
  no analog timing, SDF or silicon claim.

Read-only native observations and asserted producer, decoder, framing and
clock/history relationships support induction. They are proved, not assumed.
The newly needed relationship ties second-command history to the synchronized
first ACK falling edge; removing it permits unreachable induction states.

The endpoint follows the ninth-clock falling edge and SDA release. It does
**not** prove completion of the queued read byte, later SRAM operations, later
cached responses, repeated/warm transactions or recovery. It is a conditional
first-prefix theorem, not unrestricted I2C conformance or complete L5b. Both
compiler full-composition flags and the program-proof phase gate remain open.
The older monolithic ACK drafts remain research; this is a separate maintained
scope and receipt. Our separate formal workflow runs it; local additions still
need publication and fresh remote CI. Raw output is ignored under
`build/formal_i2c_first_ack_release/`.
