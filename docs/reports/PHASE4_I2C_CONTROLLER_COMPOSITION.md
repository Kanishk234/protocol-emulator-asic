# Conditional native-L1 composition through controller response

The [extended service-window proof](phase4_i2c_controller_window.json) in
cloud48892550034 passes unbounded induction51.686s, both covers91.089s and an
actual observer-fault FAIL/VCD50.670s. [Independent review](phase4_i2c_controller_window_review.json)
checks real CTRL/read/controller packets, physical wire/owner decoding, elapsed
clocks, absence of intervening inputs and actual release. Missing optimized
observer names are not fabricated: CTRL is decoded from actual input takes.

The [composition audit](phase4_i2c_controller_composition.json) checks five
accepted proof banks: cold interface refinement, native ACK waiting/readiness,
native first NACK, controller wire delivery and the extended service cut.
It regenerates the native proof snapshots and requires exact fingerprints;
24 functional L1 ports, initialization/host data, native RTL/config images,
literal512-word SRAM, one-clock response and actual time/grant phase match.
The comparison boundary matches the exact cold native miter. Its no-later-reply
choice is preserved until the controller take; a later real ACK reply is beyond
this endpoint. Unused L1.O1 release is checked structurally.

The proved native return bound40 clocks, ready-marker delay of one clock,
and extended wire service interval48 observer clocks apply on this mapped
interface with exact input spacing/absence/release properties. Thus the actual
memory lane is ready when the controller packet is available; ACK readiness
uses the proved free output, and NACK readiness does not need output release.
This is a compositional argument using checked interfaces, not matching two
unconnected timing numbers or accepting the failed monolithic induction.

The result is conditional cold matching-read START/address/ACK/first FF byte
and controller ACK or NACK consumption by actual compiled L1. Premises remain
initial FF/read-only SRAM, static configuration/owners, no reset in the accepted
transfer, one-clock memory returns/four-clock grants and named digital wire
schedule. This is reviewed RX-only source, not a transfer to changed-BITSYNC
hardware. Later bytes, arbitrary memory contents, warm/repeated/write/recovery
and full compiler/L5b agreement remain outside scope. Aggregate flags stay false.

The new composition CI job regenerates this audit and compares the committed
receipt exactly. Actual next cached reply->fabric/L0->native TX command is now
implemented separately, with a real passing cover/diagnostic/controls and a
corrected induction-history rerun pending. No whole-program gate is ticked.
