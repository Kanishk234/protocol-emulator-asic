# Full pin TX carrier timer bound

The full pin TX timer uses a 25-bit `ct`, but its legal range is below
`2^24`. A native ABC PDR proof shows `ct[24]` remains zero after synchronous
reset when the cached carrier-enable input is tied to the actual P-G25
predicate, `|carrier[23:9]`. The carrier value itself may change arbitrarily
at each formal clock, so the invariant does not rely on a static timer value.

The range follows directly from the RTL update cases. An active carrier has a
value of at least 512. A restart load therefore stores `carrier - 512`, which
is nonnegative and less than `2^24`. If `ct[24:9]` is zero, `ct` is at most
511 and the toggle update adds at most `2^24 - 513`; otherwise the timer
subtracts 512. Disabled periods hold `ct`. Each case preserves `ct < 2^24`.
The reset mutation that initializes `ct` to `2^24` produces a formal FAIL with
a VCD, checking that the property is live.

The independent receipt binds the regenerated native TX graph, source hashes,
PDR log and reset-control VCD. The exact coverage review maps both original
zero directions to `tb_pin.u_unit.u_tx`, `FULL=1`, `FRAC=8`; it confirms they
remain zero in the baseline and directed raw counters. This explains two
full-pin component directions without adding hits. Full-pin unresolved falls
from 17 to 15. The proof is component-scoped, so the chip total remains 1,367.

Evidence:

- [Local proof and mutation acceptance](phase4_carrier_bound_acceptance_local.json)
- [Exact raw-counter mapping](phase4_carrier_bound_coverage_review.json)
- [Reproduction workflow](../../.github/workflows/phase4-carrier-bound.yaml)

This does not close the functional coverage gate, transfer credit to the chip
hierarchy, close the protocol matrix or establish L5b. Hardware and physical
configuration are unchanged. The proof and independent artifact review passed
locally; matching cloud proof run49147319059 completed successfully, including
independent artifact review.
