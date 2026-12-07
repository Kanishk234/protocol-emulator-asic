# Checked all-slot lane payload coverage

Icarus and baseline-matching Verilator pass the same native lane test: 20
checked host register writes, 960 input-to-output forwards and 1,440 constant
operations. Every reflex slot index is exercised. Forwarding crosses both
input/output ports with all four token tags and five wide payloads; constant
operations cross all four constant indices and all six register/output
destinations. Each STEP checks input take, EXEC output-load mask, then the
exact resulting register or output token. No production source changes.

Of 4,670 original native directions, 677 were zero. These checks exercise
**334** of those (310 lane, 24 ALU); the original one structural-mask and four
assertion-diagnostic explanations remain separate. **338 remain unresolved**.
Native identities match exactly. Raw counters, source-line coverage and original
denominators are unchanged; no wildcard or chip-instance transfer is claimed.

The [receipt](phase4_lane_payload_coverage.json) binds both passing XMLs and
collectors, native source hashes, original/directed raw counters, baseline
manifest and matching tool version. Nine acceptance checker tests reject
incomplete observation counts/source inventories, booleans, changed native IDs,
wildcard credit and incorrect accounting. Raw evidence stays ignored under
`build/phase4-lane-payloads/`.

The stimulus uses STEP and free outputs. It does not claim new routine execution,
arbitrary backpressure, every operation/condition combination or complete
functional coverage. Separate functional CI includes this test on both
simulators; current additions have not passed fresh remote CI. Phase 4 stays 3/9.
