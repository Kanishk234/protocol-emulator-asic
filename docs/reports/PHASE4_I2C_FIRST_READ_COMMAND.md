# Native cold read reply admitted by U0 TX

Unbounded induction now connects raw START/address, native U0 RX, compiled L0,
full fabric/native guard and the proved cold-L1 first-reply boundary to actual
U0 TX consumption of DATA `0x70FF`. It checks that the initial cached `0xFF`
is combined with the compiled eight-bit length register, the real consumer
records the token, and its L0 producer is released before ACK high.

The [receipt](phase4_i2c_first_read_command.json) binds 72 inputs, compiled image,
logs and witnesses. Safety passes in 36.370 s; write/read/nonmatching covers
pass in 53.518 s at steps 124/133/127. The read cover includes native queued
TX state `0x28700FF1`, exact command data, actual first-cache input consumption
and output release. Blocked cold reply, corrupted native OR forwarding and
missing second-command consumer release each produce actual FAIL/VCD
(70.271/87.892/108.775 s). Source/log/witness hashes were independently checked.

The L1 reduction is justified by its separate native cold-prefix proof. Its
input premises are asserted on the real fabric, and outputs after the initial
cached reply are unrestricted. Additional producer-valid and phase/progress
relationships are assertions proved by induction, not assumed readiness or
silence. Read-only scratch observations preserve native functional text.

Premises remain static configuration/owners, START hold at least 40 internal
clocks, data high/low at least four and final address high at least thirteen,
with arbitrary longer pauses. Guard feedback is direct; the complete pad-owner
mux is not instantiated. The result ends after queued read-command acceptance.
It does not prove read-byte transmission, later SRAM access, later cached
responses, repeated/warm transactions or recovery. The original monolithic ACK draft remains unaccepted; the separate
[first wire-ACK prefix](PHASE4_I2C_FIRST_ACK_RELEASE.md) now passes safety,
covers, controls and scope review under its explicit premises. Whole L5b and both compiler
composition flags remain open. Raw output stays ignored under
`build/formal_i2c_first_read_command/`; current additions need fresh remote CI.
