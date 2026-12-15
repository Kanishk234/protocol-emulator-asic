# Reviewed baseline snapshot, not a job launcher

Use the full verification kit and the offline reference environment on
Linux: **Python 3.11.18, pytest-xdist 3.8.0, hypothesis 6.168.1**. The
software roster validator requires these versions even without executing
pytest. A different or missing prerequisite blocks reg and the bounded
gate, not other valid receipts. Use idle trusted private evidence, no
symlink components or stale module caches. No solver,
simulator, decoder, shell, Git or checkout command is run. Evidence stays
outside version control.

    python3 -B readiness.py --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b \
      --reg "$REG_DIR" --reg-sha256 "$REG_RECEIPT_SHA" \
      --rtl "$RTL_DIR" --rtl-sha256 "$RTL_RECEIPT_SHA" \
      --formal "$FORMAL_JSON" --formal-sha256 "$FORMAL_REPORT_SHA"

Use the SHA-256 of each runner's receipt.json and of the combined formal
JSON output from the **previous independent review**. Do not take digests
from untrusted inputs. They must also match the exact approved snapshot
registered in readiness.py. Reports include private path information in the
input bytes. Relocating the folder is fine, editing the records is not.
The CLI never follows command vectors, absolute source paths, URLs or
arbitrary file lists from a receipt. Every file read is bounded in size.
Keep the private archive intact; no Git checkout or inputs are distributed
with this tool.

**Default exit checks the complete suite. It must be nonzero today.**
Add --bounded to gate only the two logical receipts AND formal archive
review. Machine JSON on stdout, concise human explanation on stderr.
Status of a passing sibling remains visible even when a dependency is
blocked. Missing pairs are NOT-RUN, partial/duplicate inputs or invalid
evidence BLOCKED. FAIL outranks TIMEOUT, then unresolved stages block.
TIMEOUT is exercised as a reduction rule only; this release contains no
admitted timeout receipt. Unsupported stages cannot become green by
passing a path or claiming an upstream success. No sign-off authority.

## Admission boundaries

- reg-exact: 25 specific artifacts. Source-pinned exact 1,265 non-slow
  identities, generator and repository-audit logs, capture preflight,
  six HOST_IN schedules across three backends including the strict
  terminal receipt, prior replay, common sample/grade digests and
  simulator sidecars. The three capture preflight cases are not additional
  software tests. The five slow exclusions remain outside the scope.
- rtl-exact: 29 specific artifacts. Capture preflight, exact Icarus top and
  I2C peer XML names, simulated times and seeds, logs, ordered JSONL and
  the bounded input/output blobs for 16 decoder invocations. This reviews
  prior recorded results, not a new decode or proof that all modes work.
  The original accepted acquisition preceded final ledger validation;
  current strict ledger rules are checked on the retained bytes.
- Both use the exact historical runner receipts, not an assertion that
  either was produced by the current version. Every declared artifact is
  bound by an approved SHA-256 of a sorted relative-path-to-SHA-256 map
  (Python json.dumps(mapping, sort_keys=True).encode()). Generated
  executables, source copies, caches and unrelated products are not read.
- formal: one byte-exact accepted formal_evidence.py report, including the
  separate raw engine inventory checks. Reviews report provenance and
  proof/cover/negative identities. Does **not** reopen the original
  solver archives. For independent raw archive review first use the
  formal CLI and its separately retained seals. The integration premises,
  after-reset constraint and parameters still apply; not whole-chip.
- Two explicitly registered negative controls exercise the unavailable
  simulator and decoder failure paths. These are harness controls, not
  evidence of design defects. The CLI cannot turn either into a pass.
- A new result, even a legitimate one at the same pin, needs an independent
  review of the source, tools, exact claims and target evidence before a
  new admission entry is added. Never refresh a pin automatically. These
  checks are not signatures, live status polling or arbitrary report import.

## Controls

Use the same three paths plus the original private negative-control directories:

    python3 -B exercise_readiness.py --reg "$REG_DIR" --rtl "$RTL_DIR" \
      --formal "$FORMAL_JSON" --decoder-control "$FAILED_DECODE" \
      --missing-control "$ABSENT_ICARUS"

The exercise launches only local readiness CLI checks. It tests both exit
targets, closed-by-default and contradictory inputs, altered/resealed
claims, missing and drifted files, relocation and restoration. No original
evidence is edited.

## Remaining adapters (UNSUPPORTED here)

1. **Routed functional** needs a separately qualified netlist, cell and
   SRAM model identities, its actual design revision and mapping to the
   logical reference, exact test identities, log/exit/trace pins, and
   explicit distinction between zero-delay and delayed operation.
2. **Timing** needs verified corner, library, parasitics, clock and
   exception/constraint coverage. Keep static analysis separate from
   simulation with annotated delays and demonstrated active timing checks.
3. **Power** needs the matched workload, observation window, annotation
   coverage, activity units, model/corner identities and tool provenance.
   A toggle count alone is not power. Never infer missing values as zero.

The named dependencies are workflow requirements only; no physical
revision, readiness, activity coverage or power figure is inferred.
