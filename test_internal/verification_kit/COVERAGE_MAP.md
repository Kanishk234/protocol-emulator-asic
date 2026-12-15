# Version 1 requirements-to-evidence map

This read-only tool reports against **three explicitly admitted local archives**.
It runs no tests, reads no network sources, imports no new attestation, and
does not infer native results from cloud. No archived logs or traces are shipped
with this code. Without the original authorized archives, the rows remain
unverified and exit is 2. The immutable manifest pins are not a facility for
enrolling third-party results or reusing a prior invocation as a fresh pass.

```sh
python3 -B test_internal/verification_kit/coverage_matrix.py \
  --smoke /private/exact/r2-envelope \
  --fast /private/exact/strict-fast-archive \
  --gaps /private/exact/stage2-integrated-parent \
  --format text
```

Use the same command without `--format text` for JSON. Each lane exposes a
requirement ID, case/proof alias, evidence group, scope detail, and status.
The exact logical source is `8d2a95c3ae624690077c06562ee2ba42d78a7b0b`; the
published kit base is `905508c293cb620b6443f462c261f157324c5432` with R2 and
the Stage 2 private incremental patch. The gap archive root is the parent
containing both `release/` and the private original `replay-2/`.

## Status and denominator

- **Covered:** exact, named, admitted local evidence in that row's stated scope.
- **Partial:** bounded related evidence exists, but the broader requirement is
  not established. This is not counted as covered.
- **Untested:** no qualifying test for that requirement in these attached scopes.
- **Excluded:** separate workstream, with an explicit reason. It does not mean
  unreachable or impossible and receives no coverage credit here.
- **Unverified:** the expected archive did not pass readback admission. This
  includes missing or malformed evidence and nonpassing child results. Readback
  exits nonzero instead of substituting a stale/copied PASS from another scope.

There are 14 fixed positive claims, not an estimate of chip coverage:
2 pinned command checks, 3 independent recording comparisons, 6 unique
directed HOST_IN schedules, and 3 named directed witnesses for gaps. The
command checks are not functional coverage. Fabric has 18 observations of
6 schedules across 3 backends, not 18 unique cases; two RTL backend XML results
bind the simulator invocation. The Stage 2 integrated result has four named
RTL XML cases because it includes a separate SRAM detector control which
does not count as a positive claim. Mixed and warm oracle checks likewise do
not enlarge the denominator or establish broad mutation coverage.

The checker binds local evidence bytes to the exact trusted manifests, then
checks report status, seed, ordered and unique case identities, relevant
counts, and required child files. Fabric grades are historical outputs of
the original strict dual-simulator-plus-model scorer, not new decodes or
resimulations. For warm I²C and SRAM the checker verifies sealed named case
receipts and diagnostics from independently reviewed assertion-bearing
test modules. It is not reconstructing SDA ownership, all SRAM returned
bytes, or reset events from a fresh waveform; mutation tests against those
diagnostics only verify checker sensitivity to the logged fields. The mixed
receipt binds the separate independent decoder output, trace files, and
exact JSON data, order, and loss. Command-only smoke's summarized receipt is
pinned; the two stock command logs are checked for presence, not asserted to
have their own receipt-level digest.

Important non-claims: whole-chip structural/LEC closure, generic multi-master
fairness, sustained throughput/latency, reset-free recovery, SRAM retention,
full regression coverage, timing/SDF/power and physical signoff. Native
20-seed history amounts to 4.7M total at mixed lengths, not continuous 4.7M
or official 100M; it and scoped LEC remain outside this accounting. No
branch, toggle, assertion, or line coverage percentage is reported.
