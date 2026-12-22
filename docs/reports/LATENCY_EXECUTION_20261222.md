# TRIPWIRE latency execution · December 22, 2026

## Decision and scope

The published branch `tripwire-aditya` was checked against the remote and is
still at `2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b`. This evaluation uses
the isolated Windows worktree `latency`, branch `latency-local`; `base`
is a clean detached reference checkout. The team branch was left intact.
There were no RTL, firmware, protocol selector, spec, physical flow or CI
edits. This report supports local review of two experimental host options
and a workload-specific policy study. The sustained performance gate and
the existing source qualification audit remain open.

The acceptance contract was frozen in [LATENCY_PLAN.md](LATENCY_PLAN.md)
before local candidate measurements. [LATENCY_FOLLOWUP.md](LATENCY_FOLLOWUP.md)
records the later +25 control and the independent age and active checker
corrections. Preserve both +23 failures. All timings in this report are
modeled simulation times at 50 MHz, and all performance samples are from
directed finite runs with seed 4194304.

### L1–L5 checklist

| Lane | Evidence and disposition | Status |
|---|---|---|
| L1 Capture to SRAM | Baseline maximum 101 clocks (2.02 µs) across sustained bytes; actual 208-byte active, passive and UART-only mix comparisons below one frame. Fixed rotation and store-before-publish held. Retain deployed firmware and RTL. | MEASURED / NO CHANGE JUSTIFIED |
| L2 Batch eligibility | Corrected oldest-observed-age threshold lowers sparse p99 93.3% and short p99 74.4%. Sustained p99 unchanged. Smaller fixed threshold loses 847 sustained offers. Keep age in the test application; defer generic SDK integration. | MEASURED / WORKLOAD POLICY VERIFIED; PRODUCTION GAP |
| L3 Payload and metadata | 93,103 snapshot clocks, 38% of host service. Five split reads add 1,365 clocks (<1% of service), below 5% packing-tax gate. IRQ readiness coalesces pre-ACK status and availability and is evaluated only as an opt-in L4-facing transport option. | MEASURED / NO WRAP OR RTL CHANGE JUSTIFIED |
| L4 Release and recovery | Shared release snapshot reproduced historical candidate exactly; adding IRQ readiness improved sustained p99 5.8%, below 15% gate. All 1,024 supported P1 bytes delivered. Original +23 control failed in IRQ and combined arms, +25 and +70 report loss. Retain both options for local evaluation only. | BLOCKED / REMAINING PERFORMANCE AND QUALIFICATION GAP |
| L5 Shared scheduling | 4 active phases × 4 modes demonstrate real lane contention and 32 correct responses each. Grant max 3 clocks, next-cycle read return, direct response 35 clocks. No evidence of starvation or arbitration tail. | MEASURED / NO CHANGE JUSTIFIED |

The final fresh reviewer independently regenerated the 96 selected rows,
39 cross-simulator pairs and 45 new host test passes. All twelve ledger
mutations and all three age mutations rejected. No blocking SDK safety
defect was found under the stated contract. The reviewer required
workload-roster completeness checks, a reproducible JSON manifest and
isolated Linux output paths; these were corrected. Publication still
fails the sustained target and frozen +23 control gate.

The independent [age review](LATENCY_AGE_REVIEW.md) and [contention review](LATENCY_CONTENTION.md)
record the narrower policy and workload verdicts, including remaining limitations.

### Actual slow-byte timeline

In stock P1 the maximum delay is byte index 96. Its 27,091 clocks are
acceptance-to-store 21, store-to-commit 16, prior delivery backlog 15,394,
prior release confirmation 2,854, additional fill/ready-poll wait 0,
pre-payload status 1,058, payload including wrap split 6,690, and fresh
post-read status to delivery 1,058. The total is 541.82 modeled µs.
The host spends 2,854 clocks (57.08 µs) per clean stock release:
1,058 cursor and flags, 401 readiness, 337 ACK write, 1,058
confirmation. Actual release store overlaps confirmation. IRQ release
reduces this interval to 2,453 clocks on clean paths. The largest
combined P1 delay is 27,084 clocks, with the first batch already queued
behind the same startup pause. The individual timeline is in the evidence
manifest; stage percentiles cannot be summed.

Stock uses 27 payload transactions and 1,078 physical payload read
requests for 1,024 useful words, including two lookahead reads per
transaction. Payload clocks total 138,443; metadata snapshots total
93,103. Remaining clean host service includes readiness, release writes,
and other service phases. The 1,365 split tax is 5 × 273 clocks.
This is insufficient to justify speculative padding or wrap mitigation.
All full P1 stock batches were eligible when the reader became available.
Confirmed-release intervals for full batches were 11,387–11,660 clocks
against 11,520 incoming clocks. The combined intervals are 9,928–12,317
clocks, reflecting variable readiness and polling. A finite replay or a
mean interval cannot establish arbitrarily long sustained service.

## Matched performance

Each row describes one directed run; sample size equals returned bytes on
complete arms. p50 is the interpolated median, p95 and p99 use nearest rank.
No p99.9 is reported. Goodput is useful delivered payload from first
acceptance to final SDK delivery. Queue peak is committed but unreleased
words. The full per-workload/per-phase CSV contains all 96 selected
Verilator rows and cycle costs, with checksums and individual slow-byte
timelines in [LATENCY_EVIDENCE.json](LATENCY_EVIDENCE.json).
The compact report below uses microseconds, B/s, and integer word counts.
All supported clean rows delivered each accepted byte in order once, with
zero rejects, duplicates or reordering. The manifest includes 39 exact
Icarus/Verilator ledger pairs (38 distinct workload-policy combinations) (including the three corrected age workloads).

### Fixed-48 continuous (1,024 UART bytes)

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| p1-stock | 1024 | 416.19 | 520.96 | 534.36 | 541.82 | 194322 | 121/7 | 247 | 241.97 |
| p1-shared | 1024 | 313.23 | 450.66 | 508.08 | 541.68 | 199120 | 121/7 | 235 | 235.78 |
| p1-irq | 1024 | 343.23 | 482.58 | 517.68 | 541.68 | 199086 | 119/9 | 229 | 235.43 |
| p1-both | 1024 | 308.81 | 437.22 | 503.28 | 541.68 | 199909 | 119/9 | 227 | 234.39 |

### Continuous (2,048 UART bytes)

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| long-stock | 2048 | 402.62 | 510.36 | 529.56 | 541.82 | 202364 | 121/7 | 483 | 239.41 |
| long-shared | 2048 | 303.12 | 412.64 | 489.06 | 541.68 | 204501 | 121/7 | 473 | 236.83 |
| long-irq | 2048 | 319.23 | 453.84 | 506.58 | 541.68 | 204035 | 119/9 | 464 | 237.19 |
| long-both | 2048 | 302.24 | 408.64 | 481.04 | 541.68 | 204466 | 119/9 | 462 | 236.68 |

### Recurring 480-clock pauses

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| early-stock | 1024 | 298.31 | 402.12 | 418.48 | 423.42 | 197992 | 96/32 | 271 | 255.64 |
| early-shared | 1024 | 286.92 | 392.14 | 402.12 | 418.10 | 199626 | 95/33 | 267 | 253.58 |
| early-irq | 1024 | 290.14 | 395.12 | 409.94 | 415.40 | 199228 | 93/35 | 263 | 253.69 |
| early-both | 1024 | 289.62 | 395.12 | 409.94 | 415.40 | 200052 | 93/35 | 261 | 252.65 |

### Recurring 1,440-clock pauses

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| late-stock | 1024 | 312.98 | 418.20 | 428.32 | 433.12 | 197622 | 98/30 | 269 | 256.12 |
| late-shared | 1024 | 290.82 | 396.16 | 414.66 | 432.98 | 199760 | 98/30 | 261 | 253.41 |
| late-irq | 1024 | 300.80 | 407.48 | 423.38 | 432.98 | 199163 | 96/32 | 255 | 253.77 |
| late-both | 1024 | 295.54 | 401.18 | 423.38 | 432.98 | 199986 | 96/32 | 253 | 252.73 |

### Sparse traffic (48 UART bytes)

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sparse-stock | 48 | 1300.22 | 2332.22 | 2428.22 | 2428.22 | 19768 | 48/80 | 225 | 2595.69 |
| sparse-shared | 48 | 1300.22 | 2332.22 | 2428.22 | 2428.22 | 19768 | 48/80 | 225 | 2595.69 |
| sparse-irq | 48 | 1300.22 | 2332.22 | 2428.22 | 2428.22 | 19768 | 48/80 | 224 | 2587.33 |
| sparse-both | 48 | 1300.22 | 2332.22 | 2428.22 | 2428.22 | 19768 | 48/80 | 224 | 2587.33 |
| sparse-small | 48 | 454.24 | 805.70 | 822.78 | 822.78 | 20498 | 18/110 | 219 | 2505.56 |
| sparse-age | 48 | 107.16 | 158.56 | 162.06 | 162.06 | 20630 | 5/123 | 235 | 2489.90 |
| sparse-gap | 48 | 1310.86 | 2342.86 | 2438.86 | 2438.86 | 19681 | 48/80 | 159 | 2606.77 |

### Short traffic (48 UART bytes)

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| short-stock | 48 | 436.30 | 683.50 | 693.10 | 693.10 | 69254 | 48/80 | 61 | 788.27 |
| short-shared | 48 | 436.30 | 683.50 | 693.10 | 693.10 | 69254 | 48/80 | 61 | 788.27 |
| short-irq | 48 | 436.30 | 683.50 | 693.10 | 693.10 | 69254 | 48/80 | 60 | 779.92 |
| short-both | 48 | 436.30 | 683.50 | 693.10 | 693.10 | 69254 | 48/80 | 60 | 779.92 |
| short-small | 48 | 182.80 | 266.80 | 272.62 | 272.62 | 79132 | 25/103 | 55 | 698.15 |
| short-age | 48 | 134.89 | 168.14 | 177.74 | 177.74 | 79255 | 24/104 | 56 | 697.17 |
| short-gap | 48 | 429.88 | 677.08 | 686.68 | 686.68 | 69902 | 48/80 | 45 | 781.58 |

### Active contention (208 UART bytes, 32 active responses per phase)

| Run | Bytes | p50 µs | p95 µs | p99 µs | Max µs | B/s | Peak/free | SPI tx | Service clocks/byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| active0-stock | 208 | 426.13 | 529.56 | 539.16 | 541.82 | 151143 | 121/7 | 56 | 255.34 |
| active0-shared | 208 | 386.28 | 508.08 | 532.08 | 541.68 | 161048 | 121/7 | 48 | 235.00 |
| active0-irq | 208 | 410.04 | 517.68 | 532.08 | 541.68 | 154750 | 119/9 | 51 | 245.70 |
| active0-both | 208 | 374.25 | 503.28 | 532.08 | 541.68 | 165150 | 119/9 | 43 | 225.36 |

All four active offsets and UART-only/passive comparisons match these host-delivery metrics for each mode. The full CSV preserves all per-phase results.

### Recurring pause recovery

| Window | Mode | Worst recovery clocks | Final drain clocks |
|---|---|---:|---:|
| early | stock | 10353 | 15930 |
| early | shared | 9317 | 13814 |
| early | irq | 9317 | 13925 |
| early | both | 9317 | 12867 |
| late | stock | 2877 | 16415 |
| late | shared | 2877 | 13642 |
| late | irq | 2477 | 14009 |
| late | both | 2477 | 12951 |

Loss arms give explicit counts without latency percentiles or throughput.
The table below retains faulted outcomes and the two failed frozen
expectations.

| Workload / mode | Offered | Accepted | Stored/committed | Delivered/released | Rejected | Peak | Result |
|---|---:|---:|---:|---:|---:|---:|---|
| +22 stock/shared | 208 | 208 | 208 | 208 | 0 | 128 | clean, stress only |
| +22 IRQ/both | 208 | 208 | 208 | 208 | 0 | 127 | clean, stress only |
| +23 stock/shared | 208 | 177 | 176 | 48 | 31 | 128 | sticky loss, stopped |
| +23 IRQ/both | 208 | 208 | 208 | 208 | 0 | 128 | FAIL frozen expected loss |
| +25 all four | 208 | 177 | 176 | 48 | 31 | 128 | sticky loss, stopped |
| +70 all four | 208 | 129 | 128 | 0 | 79 | 128 | sticky loss before service |
| P1 fixed16 | 1024 | 177 | 176 | 48 | 847 | 128 | unsupported, sticky loss |

One further record may be held in an admission buffer when the ring is
full. The missing returned records in the loss arms remain explicitly
unreleased or uncommitted, rather than being counted as wire rejections.
These are intentionally bounded diagnostics. The +23 result moved
because a successful IRQ pre-ACK saves 401 clocks, allowing the
physical first release before the old reject cycle. The preregistered +25
run independently exercises loss. Neither control redefines a safe host
pause deadline. The original expected-loss checks remain in the harness.

## Implementation and independence

- `4ad91648166cea2ee33b31aa6f869ff1a5052b52` adds the reconstructed
  `Reader.release_accepted_and_read(batch, min_words=...)`. The earlier
  local patch could not be found. A validated confirmation snapshot can
  decide next-read eligibility within the call. The pending batch remains
  exclusively owned until hardware confirmation, and successor payload
  still undergoes a fresh check. Lost reply before confirmation requires
  retry of the same accepted batch. If confirmation completed before a
  successor read failed, retry the ordinary read.
- `59f1bcdec4c2ee1a05be3f03b46aa1767bd44476` adds opt-in
  `open_uart_ring(..., irq_release=True)`. Live IRQ status bit 0
  indicates U0 overrun OR late and bit 9 tracks the same HOST_IN free
  signal as host-status bit 14. Any alert triggers a direct unit-flags
  read before issuing release; late alone remains distinguishable.
  Exclusive HOST_IN ownership, a unique unchanged arm ID, no external flag
  clearing, no reset/reload during the arm, and fresh truthful transport
  replies are required. Ordinary reads and post-read validation use direct
  unit flags. The release probe remains within the call.
- `ea1854c77eedd71f702ae612f51eb7dc2bb8672c` adds 45 independently
  authored host cases. Independent implementation review approved both
  options for opt-in evaluation under P1's contract. Its separate
  fake-transport sweep exercised 224 before/after-fault positions
  (56 stock, 60 IRQ, 52 shared, 56 combined) with exact two-batch
  delivery, wrapping, busy retries and cumulative writes [133, 141].
  The reviewer noted a limitation for plausible stale/corrupt SPI replies
  and reserved IRQ combinations or non-Host malformed values. Arbitrary
  SPI corruption is outside the current transport contract; do not
  interpret the fault tests as such protection.
- `afae026` freezes the matrix; `a26eb5d0ce3fd39dc095109f2fa87516ca40b98f`
  preserves the changed startup boundary and preregisters the deeper
  control. Test-only harness and separate offline score checks, active
  fixtures and native Windows reproduction helpers are in
  `test_internal/chip/`. Review found and corrected missed release-time
  age observations and a one-cycle premature MISO-onset checker.
  Superseded ledgers remain available.
- Independent ledger review found missing raw-MISO retention and a need
  for tighter empty-poll and wire-response accounting. The detailed
  offline checker compares payload replies, cursor reads against actual
  SRAM stores, ACK ordering, slot timing, exact sample count and
  delivery/confirmation endpoints; a separate decision oracle checks
  every age poll. Twelve deliberate ledger corruptions were rejected, plus three age-poll
  corruptions on each simulator.
  Checker sensitivity is separate from physical signal integrity. The
  final matrix invokes the stronger scorer as well as the independent
  age oracle online. Its native Verilator short-age replay in
  `runs/native-final/ledger.json` matches the original corrected V3
  ledger byte-for-byte. The other historical receipts were rescored
  offline with the final scorer; observation and scheduling code was
  unchanged by this last checker-only revision.

## Correctness and regression receipts

| Check | Evidence |
|---|---|
| Original P1 + rolling + chip | 11/11 each on clean base and final candidate in Verilator 5.049. Icarus 14.0 original P1 and rolling tests passed both arms, final also passed the five chip cases. All six original P1 service records matched. |
| SDK / UART model focus | 53 stock and 98 candidate tests passed, including all 45 new host tests. Different totals are explained by the new cases. |
| Broad Python | Stock 1,225 passed / 57 failed / 6 skipped. Candidate 1,275 passed / 52 failed / 6 skipped. Actual failure analysis in [LATENCY_PYTEST_TRIAGE.md](LATENCY_PYTEST_TRIAGE.md). |
| Model/RTL lockstep | Icarus comparison of 103,085 cycles: 100,000 seed 4194304, 2,048 deterministic, 1,037 cursor-boundary. Zero divergence; no full million-cycle or 100M-cycle qualification. |
| Host and rotation checks | 16 Icarus XML testcases, including 10 native host, 2 rotation, 3 lockstep, 1 boundary with 10 directed scenarios. 5,802 rotation samples, all eight demand masks. Boundary co-sim drives SRAM cursors/flags and exercises real Host SPI RTL; full-chip fused overflow test separately passed both simulators. |
| Lost/ambiguous ACK, epoch, wrap, overrun | Directed unit tests, host boundary RTL, original reset/rearm and wrap, real full-chip lost response, and actual overflow during successor read. No duplicate delivery or ACK before app acceptance in supported cases. Reset contract requires a different arm ID and explicit resynchronization. |
| Current formal | Yosys 0.72+34 f91aacab1, SBY v0.71-7-gb21f778, Z3 4.15.5. Nine scoped channel tasks (five ABC PDR proofs, four Z3 depth-40 cover tasks), five deliberately defective channel variants fail with counterexamples. SRAM rotation safety ABC PDR PASS; Z3 depth-8 cover reaches all four slots. |
| Audit vs solver status | Both clean base and candidate repo audits fail on qualified source `src/trw_chan_prod.v`. Five of 36 physical inputs differ from the pinned physical manifest, six from the pinned formal acceptance input list. RTL, spec, firmware and physical inputs are unchanged between base and candidate. Current targeted solver passes are independent of those stale bindings. |
| Remaining suite gaps | Native independent sigrok decoder unavailable; Windows Application Control blocked the official portable executable. Full native Linux verification entry points, long lockstep qualification, formal beyond scoped targets, real hardware, place-and-route, STA, power and gate-level replay remain unqualified. No checks or CI configuration weakened. |

## Reproduction and evidence locations

Windows PowerShell, 64-bit Python 3.12.10 and project-local venvs,
cocotb 2.0.1, Icarus 14.0 devel
(s20260301-1708-geb2f75a2a-dirty, forward-reference compatibility flag),
Verilator 5.049 devel (v5.048-266-g5ab2bf1ec), behavioral SRAM,
FUNCTIONAL, SIM_ASSERT and timing enabled. See the [Windows driver](../../test_internal/chip/windows/README.md)
for pinned tool download checksums, build, chip replay and supported
limits. The venv requirements match the repository. No WSL installation
or machine configuration change was made.

From checkout root, use fresh per-run directories. For the matrix, set
`LATENCY` to the CSV row name. On Linux with the pinned environment:

```bash
repo="$(pwd)"
export LATENCY=p1-stock
export PYTHONPATH="$repo/test_internal/chip:$repo/tools"
run="$repo/runs/replay-verilator-p1-stock"
mkdir -p "$repo/runs"
mkdir "$run"  # fails if this output directory already exists
make -C "$run" -f "$repo/test_internal/chip/Makefile" \
  TB_DIR="$repo/test_internal/chip" SRC_DIR="$repo/src" \
  MACRO_DIR="$repo/macro/RM_IHPSG13_1P_512x16_c2_bm_bist" \
  SIM=verilator WAVES=0 COCOTB_TEST_MODULES=test_latency_matrix \
  COCOTB_RESULTS_FILE=results.xml COCOTB_RANDOM_SEED=4194304
```

Use isolated output/test directories for every replay so `ledger.json`
and XML cannot be overwritten. Windows uses `native.py icarus|verilator
test_latency_matrix` in a fresh output directory. The historical raw
local paths remain:

- `runs/V0–V4`: Verilator matrix (choose V3 corrected age, V4 corrected
  active). `runs/I1`, `runs/I2`, `runs/p1-stock` and other named
  directories: Icarus. The initial lowercase-v parallel batch mixed up
  environment labels; exclude it from scoring.
- `runs/V1/stress23-both`, `runs/V2/stress23-irq`: original failing XML
  and ledgers. `runs/V4/stress25-*`: additional loss controls.
- `runs/p1-minimal` and `runs/V0/p1-minimal`: minimally observed
  runs. Detailed vs minimal ledger agrees on every common field except
  policy name and omitted detailed memory trace. Across simulators
  the detailed stock ledgers are identical byte for byte.
- `runs/baseP1`, `runs/finalP1`, `runs/vbaseP1`, `runs/vfinalP1`,
  `runs/baseUART`, `runs/finalUART`, `runs/vbaseUART`,
  `runs/vfinalUART`, `runs/vbaseCHIP`, `runs/vfinalCHIP`: existing
  regression receipts.
- `runs/digital/verified.json`, `runs/proof/verified.json`,
  `runs/proof/mismatch.json`: scoped verification, sources and audit.
  Reproduction helpers in `test_internal/chip/windows/{digital,proof}`.
- `runs/ifault`, `runs/vfault`: genuine P1 overflow.
  `runs/scorer-mutations.log`: offline corrupt-trace controls.

Use `python test_internal/chip/latency_manifest.py` from
the project venv for the CSV and detailed JSON, or
`python test_internal/chip/latency_score.py runs/V0/p1-stock/ledger.json`
for a single ledger. `python test_internal/chip/latency_mutations.py
runs/V0/p1-stock/ledger.json` verifies scoreboard sensitivity.

## Publication recommendation

Ready for local engineering review, with explicit experimental scope.
Retain ordinary fixed48 for sustained traffic and existing default
release semantics; retain both local opt-in APIs for bounded P1
research. The age policy is the highest measured sparse and short
traffic improvement, but remains a test application policy until
the SDK has a reviewed monotonic observation tracker, known-tail vs
stream semantics, pause and composition qualification. Reject fixed16
as an indiscriminate sustained policy. Defer SRAM packing, lane scheduling,
and RTL redesign until matched measurements demonstrate a limiting
resource. Higher SPI rates or hardware metadata interface changes require
their own timing, correctness, power and physical qualification.

Do not promote or publish the combined option as a completed L1–L5 fix.
The 15% sustained p99 gate, frozen startup expectations, independent
decoder coverage and stale source receipts remain open. The next
engineering opportunity is a coherent protocol-level reduction of
serial metadata overhead, with a fresh preregistered safety and
performance comparison. There is no technical basis yet for removing
post-read validation, assuming ACK success, or discarding low-tail
samples. No GitHub push, merge or hosted CI was requested or performed.
