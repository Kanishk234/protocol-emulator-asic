# TRIPWIRE — Round 2 Full-Chip Qualification & Performance Rebaseline

**Status:** **`A` vs `B` verified & independently reviewed (`GO`); Integrated candidate `C` is `PENDING_NOT_YET_AVAILABLE`.**

This report records the reproducible baseline comparison between the original December 11, 2026 baseline **`A`** and current `main` **`B`**. Open draft PRs `#17`, `#22`, `#23` (held until **2027-01-18**), `#24`, and `#25` remain unmerged; no speculative integrated design is fabricated as `C`, and no isolated PR gains are summed.

## 1. Comparison Revisions

| Revision | Full SHA / Tree | Date | Summary |
| --- | --- | --- | --- |
| **A — Original baseline** | `8d2a95c3ae624690077c06562ee2ba42d78a7b0b`<br/>tree `c657c98848beaa93804d342a75cbf05d654f9a96` | 2026-12-11 | Stock 2 lanes, 4 timed pin units (U0 full), 512×16 1P SRAM, mod-4 arbiter, S0 priority, 20 ns (50 MHz), P2/P6 off. |
| **B — Current `main`** | `68e75807532cf538e5d5e4608b4cf5da65a35729`<br/>tree `20e6ddc6aaaf3078b1d46cb0cd244559e0e5a113` | 2026-12-26 | Merged PRs `#1`, `#2`, `#3`, `#4`, `#15`, `#16` (`v1.1.0`), `#19` (#9), `#20` (#12), `#21` (#10, isolated only). Default RTL keeps `C0` mod-4 arbiter, `S0` priority, P2/P6 off. |
| **B_fbf — Code-equivalent CI** | `fbf229cb3fc2f51e157d7e94cc9827218be8f882` | 2026-12-26 | 1 docs/writeup commit behind `B` (`docs/WORKLOG.md`, `fpga/pynq-z2/RESULTS.md`, `writeup/*` only). **79/79** CI `SUCCESS` + `nightly` `SUCCESS`. |
| **`v1.1.0` frozen release** | `a04661389a8c6cf2ca8123534ca801d7d2bfed6d` | 2026-12-24 | Across 37 physical/workflow files (`src/`, `macro/`, `info.yaml`, `.github/workflows/gds.yaml`), `B` differs in 1 line only (`info.yaml` `author:` metadata); 36/37 blobs byte-identical. |
| **C — Accepted integrated design** | **`PENDING_NOT_YET_AVAILABLE`** | — | Pending team decisions on PR `#17`, `#21` (`C2`/`C4_wc`), `#22` (`S7_toggle` + `!rt_ok` priority delta), post-`2027-01-18` PR `#23` reconciliation, Issue `#13` PnR/STA/power, and Issue `#18` PYNQ-Z2 validation. |

## 2. Scorecard (`A` vs `B`, `C` Pending)

| Metric | A (`8d2a95c3`) | B (`68e75807`) | C | Δ (A→B) | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Hosted `repo-audit` | `FAILURE` (693/694; stale `src/trw_pin_tx.v`) | `SUCCESS` | Pending | FAIL → PASS | A `48709872349` · B `51995347703` | **PASS (B)** |
| Hosted `unit` pytest | 1,265 pass (304.83 s) | 1,775 pass (962.82 s) | Pending | +510 (+40.3%) | A `149730190114` · B `160762808500` | **PASS (B)** |
| Hosted `nightly` full pytest | 1,270 pass (788.10 s) | 1,781 pass (918.49 s, `B_fbf`) | Pending | +511 (+40.2%) | A `49865289284` · `fbf` `51958821111` | **PASS (B_fbf)** |
| Local `tools/tripc/tests` | 281 pass (37.94 s) | 403 pass (23.29 s) | Pending | +122 (+43.4%) | Local Windows Python 3.12 | **PASS** |
| Local `tools/tripsim/tests` | 138 pass, 2 skip (1.45 s) | 150 pass, 2 skip (1.87 s) | Pending | +12 (+8.7%) | Local Windows Python 3.12 | **PASS (2 skip)** |
| Hosted Icarus RTL XML (0 fail/skip) | 207 (10 XMLs) | 377 (17 XMLs, `B_fbf`)* | Pending | +170 (+82.1%) | A `16488705089` · `fbf` `17897358936` | **PASS (B_fbf)** |
| Hosted Verilator RTL XML (0 fail/skip) | 207 (10 XMLs) | 350 (15 XMLs) | Pending | +143 (+69.1%) | A `16485587722` · B `17930559674` | **PASS (B)** |
| `random-draw` (Verilator) | Not present | 39 (10 + 29, 0 fail/skip) | Pending | New | B `17931512508` | **PASS (B)** |
| `protocol-envelope` model / native XML | Not present | 92 model / **38 unique native XML** per sim† | Pending | New | B `17930153146` · `17930792592` · `17929919284` | **PASS (B)** |
| `protocol-envelope` cross-sim parity | Not present | 53 rows compared, **0 diffs** | Pending | New | B `17930364779` | **PASS (B)** |
| `phase4-functional` / `formal` | 56/56 · 8/8 | 58/58 · 3/3 consolidated | Pending | +2 jobs | A `48709872435`/`48709872398` · B `51995347684`/`51995347751` | **PASS (B)** |
| `programs/*.trw` count | 30 | 129 (100% compile) | Pending | +99 (+330.0%) | Local worktrees | **PASS** |
| Shared 30 slots / urgent / compile ms | 257 / 35 / 36.20 ms | 257 / 35 / 36.56 ms (29/30 identical; `usb_ls.trw` SRAM 336→380) | Pending | +0.36 ms (+1.0%) | `exact_slot_sram_stats.json`, `round2_ab_timings.json` | **NO REGRESSION** |
| All 129 `B` slots / urgent / SRAM peak | N/A | 794 slots (mean 6.16, max 24), 57 urg, SRAM mean 97.31 / **max 495/512 (96.7%)** | Pending | N/A | `exact_slot_sram_stats.json` | **MEASURED** |
| Periodic `(997,991,17,5)` | `unknown` @ 100k (7.064 ms) | Legacy `unknown` (7.010 ms); new **`periodic_math.v1`**: `no_overrun` (**0.0037 ms**)‡ | Pending | New solver | `round2_ab_timings.json` | **PASS** |
| Active-workload power / energy/byte / SDF GLS | Not measured | Not measured | Pending | N/A | No gate-level VCD/SAIF + delivery window | **GAP** |

- \* Exact `B` (`68e75807`) had `76/77` check-runs `SUCCESS` with `unit/rtl` (Icarus) still in step 10 at snapshot time; code-equivalent `B_fbf` (`fbf229cb`) completed `79/79` `SUCCESS` with `377/377` Icarus XML tests (`+27` vs Verilator's `350` is Icarus-only `chan/results_admission.xml` 6 + `chip/results_links.xml` 21).
- † Each `envelope-*-default.zip` stores two byte-identical 38-test XML files (`build/protocol-envelope/results.xml` and `test_internal/chip/results_envelope.xml`); unique test count is **38** (not 76). In the 45-row receipt: 12 UART + 9 I²C `PASS`, 1 `KNOWN_NEGATIVE_REPRODUCED` (`i2c/legacy_late_stop_control`), 6 `normative: false` out-of-envelope UART baud-mismatch controls (`cpb45` +11.11%, `cpb47` +6.38%, `cpb53` −5.66%, `cpb55` −9.09%, all `recovery_exact: true`), and 17 SPI/mixed rows verified identically across both simulators.
- ‡ Compares `B`'s new closed-form `periodic_math.v1` (`analyze_periodic_blocking_fast`) against legacy bounded-horizon `analyze_periodic_channel` (which remains ~7.010 ms on `B`).

## 3. Physical Reference & Unmeasured Gaps

- **`v1.1.0` (`a0466138`, run `51506495934`, 36/37 physical blobs match `B`):** 44,068 std cells / 104,352 total, 2,436 flops, 2,062 latch bits, 57.67% util, 0/0 overflow, M3 52.08%, 55 min detailed route; timing repair added 12,137 buffers/delay cells (145,061 µm², 21% of cell+SRAM area).
- **Stock `900aa40a` timing ref (`51461981663`):** functional setup reserve **+11.678 / +7.610 / +0.572 ns** (fast/typ/slow); hold **+0.108 / +0.315 / +0.683 ns**; 0 TNS.
- **Draft PR `#17` ref (`1c877faf`):** slow setup reserve shrunk to **+0.029 ns**. **Draft PR `#23` (`cca0cc1a`, held until 2027-01-18):** `gds` failed slow-corner setup, `MaxSlewViolations`, and DRT missing-route warnings (`hold6553/A`).
- **Active-workload full-chip power, energy/byte, and SDF GLS:** **not measured** on any revision.

## 4. Machine-Readable Artifacts in This Directory

- `round2_manifests_and_scorecard.json` — full SHA/tree provenance, CI run IDs, artifact SHA-256 digests, missing `C` integration decisions, and measured metrics.
- `exact_slot_sram_stats.json` — exact slot, urgent-slot, and SRAM word statistics across `A` (30), `B` shared (30), and `B` all (129).
- `round2_ab_timings.json` — clean median-of-5 compile timings and periodic-math solver timings.

## 5. Prioritized Remaining Problems

1. **[HIGH]** No accepted integrated chip `C` yet (PR `#17`, `#21`, `#22`, post-`2027-01-18` PR `#23`).
2. **[HIGH]** Physical timing closure & PR `#23` GDS failure (`U0` config latch cones; 21% timing-repair area).
3. **[HIGH]** Residual `B` production-default limits (`i2c/legacy_late_stop_control`, 8 Mbaud UART overrun under `C0`, `S0` triple-flood starvation).
4. **[MEDIUM]** Zero active-workload full-chip power, energy/byte, or SDF GLS evidence.
5. **[MEDIUM]** Peak firmware SRAM utilization at **495 / 512 words (96.7%)** (17 words headroom).
6. **[MEDIUM]** Team-owned hardware validation (`#18`): `i2s` 24.4 kHz stall/cutout, Laptop B HDMI DDC anomaly, USB host untested, UART partner tested only at 115200 baud.
7. **[LOW]** Duplicate 38-test XMLs inside `envelope-*-default.zip` and PR `#25` UART `sigrok-cli` stimulus sourcing.
