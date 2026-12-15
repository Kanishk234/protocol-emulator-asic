# Lean TX: opt-in native proof receipt check

This checks **one local proof bundle**, not the historical coverage reports.
No changes to RTL, assumptions, default discovery, CI or archived receipts.
The native proof targets `trw_pin_tx` with FULL=0, USE_LEVEL_CACHE=1 and
FRAC=8. After its first synchronous reset, 47 carrier/PULSE state bits
(ct, cph, pt, ps, pl_ph) must remain zero. It says nothing about shared
timers, FULL=1, whole-chip coverage or physical signoff.

## Reproduce privately

Use Python 3.11+, Linux, Git and OSS CAD Suite 20260629 on PATH
(Yosys 0.66+179, SBY v0.66-4-gd3e72d2, Z3 4.15.5). Use trusted, idle
local files, LF checkouts and paths without symlinks. From the team
checkout root, point `TRIPWIRE_ROOT` at a **separate clean disposable**
checkout of the source pin. Do not reuse an existing build directory.

```bash
(
  set -eu
  kit="$PWD/test_internal/verification_kit/lean_tx"
  cd "${TRIPWIRE_ROOT:?choose the separate pinned checkout}"
  test "$(git rev-parse HEAD)" = 8d2a95c3ae624690077c06562ee2ba42d78a7b0b
  test -z "$(git status --porcelain)"
  run="$PWD/build/formal_lean_disabled_state"
  test ! -e "$run"
  timeout -k 5s 180s python3 -B scripts/formal_lean_disabled_state.py
  digest=$(sha256sum "$run/result.json" | cut -d' ' -f1)
  printf 'Keep with the private run record: %s\n' "$digest"
  opts=(--source "$PWD" --run "$run" --receipt-sha256 "$digest")
  python3 -B "$kit/review.py" "${opts[@]}"
  python3 -B "$kit/exercise.py" "${opts[@]}"
)
```

For later review, pass the **previously recorded** SHA-256, not a new
digest derived from untrusted material. Retain the complete SBY folder
privately. The scripts do not run the input code. A MATCH establishes
consistency, not authenticity, filesystem race safety or freshness;
log producers are trusted. The pin identifies five input files verified
by byte content, not the rest of the checkout. Only the reproduction
step checks Git HEAD. Editing other files or using a different pin does
not qualify any other source revision.

## What a match means

- One unbounded ABC PDR safety proof. Two Z3 covers reaching SHIFT and
  CLKGEN accepts at step 2. The reset, carrier and PULSE **mutants must
  fail** at the intended assertion (steps 2, 4, 4), with counterexamples.
- The adapter checks the exact receipt schema, parameters, durations
  within the timeout, task logs, engine and terminal statuses, staged
  sources and SBY configurations, and the two cover and three fault VCDs.
  Each status file's third field must match the hashed console's elapsed
  process seconds (CPU, not wall time). JUnit XML and YW witness contents,
  model intermediates and other sidecars are not checked.
  The checks deliberately require this toolchain's formats and witnesses.
  A different valid witness is a mismatch to review, not an RTL failure.
- The stage and waveform pins are SHA-256 of Python
  `json.dumps(mapping, sort_keys=True).encode()`, mapping bundle-relative
  paths to SHA-256 hex. Staging includes 5 task configs and their 15
  source copies, plus the 4 preparation directories' 16 inputs. The
  marker pin uses the same encoding with task names mapped to their
  PASS/FAIL lines excluding the two elapsed-time lines. These stable
  fingerprints matched two local runs. Never auto-refresh pins.
- `exercise.py` requires a real matching bundle. It rechecks a positive
  copy and runs 25 negative controls in a temporary directory, including
  re-sealed invalid receipts, swapped evidence and a missing waveform.
  A rejection exits nonzero in the reviewer. No result is written into
  any archived report. Do not substitute the new receipt for the
  historical one or count historical zero-state explanations as hits.
