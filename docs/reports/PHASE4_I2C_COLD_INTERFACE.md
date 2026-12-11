# Conditional cold first-byte composition with native L1

Cloud [48830431663](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48830431663)
at `b27916a0` passes native unbounded PDR22.530s and wire unbounded induction
41.673s, native covers12.293s and wire cover55.496s. Wrong native-boundary and
erased input-gap controls produce actual FAIL/VCD6.181/12.595s.

The native theorem includes arbitrary heads on unavailable ports and a proved
match between the actual reset/time counter and four-clock grants. The wire
theorem establishes no L1.I0 input, exact CTRL3009/read DATA1 delivery with at
least two clocks between takes, no later input before first-byte completion,
monotone output release and at least48 observer clocks after read direction.
Existing assertions remain; no favorable equality/history is assumed.

Independent review validates all proof/config/status/log/source/witness bindings,
native SRAM/return and wire/owner decodings. It regenerates the actual native-L1
wire context for structural cut review, without claiming the timed-out monolithic
proof passed. Twenty-four functional lane ports, identical native RTL/config
images/host initialization, literal512-word SRAM contents, one-clock returns,
the actual time/grant phase and RUN up to the first endpoint are checked.
The comparison boundary is exactly extracted from that wire context, choosing
its admissible no-later-response behavior. Actual-head qualification is broader
than the unavailable full-fabric inputs. Native interface trace inclusion and
these checked context premises connect the proofs; matching40 and48 alone does
not. Decoded covers observe31 clocks to native return,103 CTRL-to-direction,
and81 direction-to-wire-end clocks; these are examples, not worst-case bounds.

This establishes a **conditional compositional START/address/ACK/first FF wire
byte result with actual compiled L1 and native owner feedback**, and records
first-cache routine completion before the endpoint. It is a composition of the
named unbounded interface/wire proofs, not a monolithic full-design proof.
[Proof receipt](phase4_i2c_cold_interface.json) and
[independent cut review](phase4_i2c_cold_interface_review.json) retain scope.
The reviewed source is the RX-only branch, not a physical qualification of the
separate changed-BITSYNC branch. No gate closes.

Cold initialization, initial FF/read-only SRAM, static configuration/owners,
one-clock SRAM/four-clock grants and declared digital wire timing remain
premises. This does not prove arbitrary initial memory, later controller ACK/
NACK delivery, subsequent data, warm/repeated transactions, writes/recovery,
analog timing or complete L5b/compiler agreement. Whole compiler-composition
flags remain false. Next: extend actual wire delivery through controller response,
then connect the accepted queued-read and write components to that behavior.
