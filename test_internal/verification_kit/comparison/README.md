# Offline comparison controls

This is a **synthetic test of the comparison logic**, not a TRIPWIRE measurement.
The two arms are invented JSON records. No design, source checkout, simulator,
network, model or stored credentials are needed. No files are written by the CLI.

Run from this directory with Python 3.11+ (stdlib only):

    python3 -B -m unittest -v test_compare
    python3 -B compare.py fixture --pin b48dbd28a79e5587c586a858a7144dbd1027e56cfe98a3e8cb68d12c30517fd8

Expect a tradeoff: lower latency, lower throughput and higher idle count.
Idle starts at zero, so the relative change is null (not zero or infinity).
These values were chosen to exercise the math, not generated from the workload.

## Contract

- Supply an independently trusted SHA-256 pin for the exact manifest bytes.
  The manifest pins the exact UTF-8 JSON receipt bytes and workload bytes.
  The four fixed files must be regular, unlinked-by-symlink, nonempty and
  at most 1 MiB each. Preserve LF endings. Duplicate JSON keys are refused.
- The two **synthetic source descriptors** are ASCII label maps. Their SHA-256
  covers compact sorted-key JSON with no whitespace. Exactly the named variable
  must differ, with the two declared settings. A receipt cannot exchange arms.
- Both arms must match the predeclared workload digest, integer seed, tool,
  runtime, clock in Hz, half-open cycle window, scope, metric set, units and
  denominators. Preference (higher or lower) is fixed in the plan, not chosen
  after seeing an arm. No unit conversions or pooling of different workloads.
- Every gate (correctness, timing and signoff) is mandatory in both arms.
  These labels represent synthetic gate outcomes in the stated context only.
  A missing, unavailable or invalid gate, incomplete arm, malformed input or
  checksum mismatch means **no comparison**, exit 2. A known failure on an
  otherwise valid pair returns **gate_failure**, exit 1, listing the affected
  arms and gates. Neither path emits deltas or a Pareto result.
- Only valid all-pass pairs produce **compared**, exit 0. Raw measurements
  must be nonnegative finite JSON numbers of at most 32 significant digits
  and decimal tuple exponents within [-100,100]. Outputs are decimal strings.
  Delta is candidate minus baseline in the original unit. Relative percent is
  100 times that difference divided by baseline, rounded once to 12 significant
  digits (nearest, ties to even), or null at zero baseline. Dominance means at least one strict
  improvement and no regressions, accounting for metric direction. Both
  directions changing gives a tradeoff; neither gives equality. There is no
  scalar score and exit 0 does not mean the candidate won.

## Limits

Pins detect drift only relative to a trusted plan. This is not authentication,
a defense against concurrent file replacement, proof of actual execution,
statistical significance or signoff. Do not replace the supplied pin with one
computed from unknown inputs. Real use needs a separate, independently reviewed
adapter that binds clean revisions, exact changed inputs and raw evidence to the
same frozen measurement protocol. Real signoff must come from the applicable
verification flow, never from these synthetic labels.
