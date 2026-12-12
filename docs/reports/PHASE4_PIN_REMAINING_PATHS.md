# New native pin checks for remaining dynamic gaps

Three new finite cases in test_internal/pin/test_pin_remaining_paths.py pass
on system Icarus for both FULL0 and FULL1: six passing cases, no failures/skips.
The complete collector was also exercised on a separate exact7c75db9e checkout.
No new raw-counter hit or coverage-gate acceptance is claimed yet.

The two TX cases exercise both bit orders with25 bursts of15 bits each, a
5+1/256-clock period and all-one/zero/mixed payloads. Every pad clock and token
take is checked against P4 arithmetic.375 transmitted bits cross an entire
low-fraction carry, making a missing fractional contribution externally
observable. This targets high shift-register bits and odd fractional residue;
internal toggles are not used as the functional oracle.

The RX case aligns a manual SAMPLE and a native linked edge at clock22.
P-G11 requires exactly one DATA1 publication, the additional sample discarded,
sticky OVERRUN from23 onward, and explicit clear observed at41. These exact
external/producer/status observations are asserted, including no duplicate
publication and no LATE. Intentional sample loss is not a hardware bug.

## Source-bound incremental collection

The separate phase4-pin-remaining workflow runs only these three cases for
both FULL settings and both native simulators. Verilator is pinned to the
baseline5.049 suite. Its candidate checkout is exact qualified7c75db9e;
all36 physical inputs are checked before running. The new test is an explicit
untracked overlay, separately hashed and bound to the orchestration revision.
It is never attributed to the older candidate Git revision. Candidate tracked
inputs are hashed before/after, and each witness's source inventory is checked.

Only Verilator emits new native counters. Raw counters, XML, logs, three
functional witnesses and receipts remain ignored build/artifact data. An owned
previous output is archived before rerun, preventing stale XML/counters or
witnesses from being reused; unexplained output is preserved and refused.
Three provenance tests cover those cases.

After cloud completion, compare exact native identities and source/tool/bench
bindings against48892549945 plus48939293933 and the source-identity addendum.
Original denominators and earlier counters remain intact. Existing accepted
source explanations must not conflict with newly observed hits. No wildcard
per-instance or chip-hit transfer is permitted. Until that review, remaining
counts stay133 full-pin,31 lean-pin and1446 chip. No new physical run is needed.

## Cloud acceptance

All four jobs of49013040430 pass:12 exact cases, no failures/skips. The independent
review verifies matching422-input baseline inventory, actual historical overlay/
runner Git objects, raw hashes, XML cases, functional witnesses and exact pinned
5.049 counter identities. It accepts15 newly exercised directions per component,
leaving118 full-pin and16 lean-pin unresolved. No chip credit is inferred.
Read phase4_pin_remaining_review_49013040430.json for exact native identities.
