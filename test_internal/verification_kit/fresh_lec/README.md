# Fresh mapping replay (opt in; local, digital, two-state)

Rebuild five blocks from the **same** source used in both halves, map through
D-050 dfflibmap + ABC, read back Liberty functions and run the reviewed SAT
queries. This is independent of `formal_evidence.py`, the readiness gate and
CI. It never consumes an archived routed design. No changes to RTL.

Use a trusted Linux x86-64 machine, Python 3.11+ in the project environment,
an LF checkout, OSS CAD Suite 20260629 (Yosys 0.66+179 e74db6dea) and
the IHP sg13cmos5l standard-cell typical 1.20 V 25 C Liberty named in
`formal/equiv.sh`. No install or fetch. The four `src/` inputs in this checkout
must match the exact bytes at `8d2a95c3ae624690077c06562ee2ba42d78a7b0b`;
this checks the files, not Git HEAD or the rest of the tree.

From this folder, set SUITE to the suite directory, LIBERTY to the .lib file
and SCRATCH to an existing private absolute directory outside the checkout.
Use real paths without symlinks; SCRATCH must support execution and contain
only letters, digits, /, _, dot or hyphen. Allow 200 MiB free. Use trusted
local storage and an idle machine. This is not a sandbox.

```sh
TMPDIR="$SCRATCH" python -IB exercise.py -v
python -IB replay.py --suite "$SUITE" --liberty "$LIBERTY"
# Only the following command runs any tools:
python -IB replay.py --suite "$SUITE" --liberty "$LIBERTY" --run-in "$SCRATCH"
```

The first command runs offline controls, including isolated short-lived
shell/sleep helpers for lifecycle testing (no synthesis or solver).
The second command checks input hashes only. The third creates a fresh
private child, stages only pinned tool files (including loader, helper and
techmap) and uses a fixed process environment and short relative TMPDIR.
The recipe hash is verified before reading any scripts. No arbitrary Yosys
options or input scripts. Only the staged tool directory is temporary.
Keep the whole run private: **it contains copies of the Liberty, sources,
generated netlists, exit codes, scripts and logs**. Do not commit it.

Limits: 180 s total replay budget, 45 s per synthesis, 30 s per other job,
SAT timeouts 8 s for sync and 20 s otherwise. Each tool process has a
2 GiB address-space cap, 45 CPU seconds and 32 MiB per file.

Use the **single-threaded CLI** with default SIGCHLD and no other reaper.
On Linux the runner temporarily adopts orphan descendants (subreaper).
It starts each tool in a new session, retains the leader's PID with WNOWAIT,
and sends KILL to that initial process group before reaping on every outcome,
including a normal leader exit. No group signal is sent after reaping.
There is a separate 2 s cleanup grace to collect the leader and adopted group
children. A zero exit with an uncollected helper is rejected. The private
.exit and .adopted files record the leader result and helper count. INT,
TERM, HUP and QUIT received during supervision request cleanup and abort.
This is for the pinned, cooperative toolchain only: not cgroup isolation
or a guarantee against a helper changing groups/sessions, uninterruptible
kernel waits or a forcibly killed runner.

Nonzero exit, timeout, cleanup failure, unexpected warnings,
missing evidence or digest drift blocks admission. The only accepted
warnings are two ABC combinational-network notices per non-sync synthesis.
A different graph or witness needs review, not automatic rebaselining.
A mismatch with this frozen replay is not by itself an RTL defect.

## Acceptance and interpretation

Require exit 0 **and** the final `result.json` in the fresh directory:
50 jobs = 14 graph builds, 18 proof queries with no counterexample,
12 expected counterexamples and 6 positive witnesses. Zero tool exit
alone is insufficient. The deliberately failing properties use `-falsify`.
Their SAT logs must contain the exact expected failure, not an engine error.

`recipes.json` contains the reviewed scripts as arrays of lines, the original
review seal IDs as provenance, and hashes of exact build outputs and SAT
transcripts. Generated netlist, graph JSON, proof RTLIL, full SAT constraints
and all model rows must match; SAT timing footers are not hashed. Q count,
clock, independence, state exposure, output widths and injected-fault frames
are also checked directly. The first reset is synchronous active-low.
Each frame samples immediately before one common positive edge.

- **sync W=16**: 32 Qs on each side and 32 in a separate two-edge reference.
  No reset. Arbitrary inputs and independent startup. Check frames 3–8,
  demonstrate disagreements in 1–2 and flip only mapped input bit 0 at
  frame 1 for a mismatch at 3. Not metastability or CDC verification.
- **consumer N=5/6/7**: standalone, all 39 outputs including disabled heads,
  frames 2–5. Check 26/27/28 Qs, including the select mask, count base and
  both pending flags. Directed tap replacement, take, clear and invalid
  selector. Suppress the last load only on the mapped side: differences at
  5–6 (N=5) or 9–10 (N=6/7), then recovery. N=5 saturation witness starts
  saturated and does not prove reachability.
- **fabric**: nine real consumer instances at fan-ins 6,7,6,7,5,5,5,5,6.
  All 342 outputs, frames 2–4. Confirm the exact reviewed 52-link graph
  and 241 Qs per side. Selector 4 directs P8 to C0 and C4, P0 to C8.
  The trace distinguishes blocking release and tap loss; suppressing mapped
  P8 load at frame 7 produces divergence at 8–9 only after reset. Producer
  inputs are free ports, not producer, lane or host implementations.

Consumer and fabric base: independent initial states converge after one
reset edge (packed state 1026 per consumer). Step: identical current state
implies identical current and next outputs and state. Inputs stay shared
and free, including invalid selectors, concurrent operations and later
resets, with injected fault off. No-reset controls must diverge; the
standalone consumers also have a faulted-step control. This is preservation
of digital behavior after reset, not proof that the behavior itself is the
desired specification. No timing, power, full-chip, protocol or release claim.
