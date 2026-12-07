# Native first I2C ACK command consumption

Unbounded k-induction now connects raw sampled START/address to actual native
U0 ACK command consumption and release of its L0 producer. This extends the
[availability endpoint](PHASE4_I2C_FIRST_ADDRESS.md): it checks the real consumer
sequence and all-taken release, not merely a token visible at the port.

The [receipt](phase4_i2c_first_command.json) binds 72 source/dependency inputs,
compiled image, safety log, three reachable endpoints and three real fault
witnesses. Safety passes in 31.973 s; matching write/read and nonmatching covers
pass in 50.100 s at steps 124/124/127. Blocked native TX, corrupted TX command
and missing fabric consumer release each produce FAIL/VCD (47.300/62.721/
65.768 s). All source/log/witness hashes were independently rechecked. Cover
VCD review confirms DATA0 at the actual command input, one take for matching
addresses, recorded consumer sequence and producer release; nonmatching has
no TX command. Earlier results with an incomplete source inventory are rejected
as acceptance receipts and retained separately under ignored build output.

The graph uses compiled L0 slots/registers/constants, native synchronized U0
RX/TX, native producers/full fabric and native guard. Cold L1 is reduced using
the independently proved CTRL/first-response boundary, with later output traffic
unrestricted. Its input premises are asserted on actual fabric delivery.
Configuration/owners are static, START hold is at least 40 internal clocks,
data high/low phases at least four, and the final address high at least thirteen;
safety permits arbitrary longer pauses. Guard feedback is direct; the full
pad-owner mux is not instantiated. These remain conditional digital premises.

The endpoint stops before ACK wire transmission or cached read-command
consumption. It does not prove later SRAM operations, queued/repeated
transactions, read data transmission, recovery, unrestricted I2C conformance
or complete L5b. No compiler-composition flag or phase gate is promoted.
Our separate formal workflow now runs the script; current changes still need
publication and fresh remote CI. Raw evidence stays under ignored
`build/formal_i2c_first_command/`.
