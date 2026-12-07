# Native cold L1 first cached reply

The compiled guarded-memory target's native L1 now has an unbounded cold-prefix
proof: starting from its actual initial registers/slots/constants, one CTRL
`0x3009` followed by one DATA direction is consumed immediately at the input
boundary. Read direction produces the first DATA `0x00FF` cached response at
the next EXEC; write direction produces none at its consumption endpoint.
Publication gaps and monotone output-release delays are arbitrary.

The [source-bound receipt](phase4_i2c_first_cached_reply.json) records ABC PDR
PASS in 2.791 seconds, three covers in 4.894 seconds, and a real native wrong-
reply mutation FAIL/VCD in 4.347 seconds. Read-only scratch lane observations
retain the native functional source. The independent input schedule holds each
head until actual native take; there is no always-ready output premise.

The endpoint is first read-response visibility or write-direction consumption.
It precedes SRAM access: the first read CALL may already have entered the
pipeline, but no later routine or memory result is substituted or claimed.
RUN is halted at that observer endpoint; this does not prove later behavior of
an always-running lane. This is a cold first-transaction lemma, not warm/repeated
START, arbitrary memory contents, later response ordering or recovery proof.

The ACK composition must check the actual CTRL/direction input premise and
initial image, and must leave later outputs unrestricted unless separately
proved. A matching first response does not justify assuming later outputs
absent. The separate actual-L1 wire witnesses corroborate only their three
finite schedules. Neither compiler-composition flag or Phase 4 gate changes.

Run `python scripts/formal_i2c_first_cached_reply.py` in the project venv with
the formal workflow's pinned CAD Suite appended to PATH. Raw output stays in
`build/formal_i2c_first_cached_reply/`.
