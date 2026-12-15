# Opt-in verification controls

This directory adds opt-in verification tooling and tests only. It does not replace the project regressions
or qualify a new RTL revision. No default test discovery, workflow, RTL or
physical design settings are changed. Run these checks explicitly.

- **runner.py** launches selected checks against a separately pinned checkout.
- **metrics** checks event accounting on a synthetic two-subscriber trace.
  Delivery opportunities count subscribers, not just offers.
- **comparison** checks the math and rejection rules for invented inputs.
  Its timing and signoff fields are fixtures, not measurements or approvals.
- **real_trace** compares six directed HOST_IN schedules on the pinned model
  and two RTL simulators. This is a channel component experiment only.

See [the comparison controls](comparison/README.md) and
[the strict channel replay](real_trace/README.md). The synthetic comparison
tool is not an importer for simulation results. Run the strict replay with
its separate pinned reference and toolchain. Without TRIPWIRE_ROOT its
model tests will skip. Only the v2 wrapper qualifies a complete channel replay.

For the local baseline, run selected baseline checks against a **separate** pinned checkout, or summarize a normalized fabric trace. The kit itself does not bundle design sources, foundry materials, decoders, reference captures or CI artifacts. No hardware modifications, physical sign-off or tapeout claims.

## Offline smoke checks

From this directory on Linux with Python 3.11+:

```sh
python3 -B -m unittest discover -s metrics -p 'test_*.py' -v
python3 -B metrics/trace_metrics.py metrics/four_clock_fixture.json
python3 -B runner.py --help
(cd comparison && python3 -B -m unittest -v test_compare)
```

Expect four metrics tests and fifteen comparison tests to pass. The **synthetic** ten-cycle fixture has two accepted offers, four subscriber opportunities, three takes and one tap miss. Its loss fraction is 1/4 of subscriber opportunities, not 1/4 of source tokens. Its nearest-rank p95 take latency is four cycles. Only drained windows with a known outcome for every routed subscriber are accepted. An undefined rate is null.

Run `python3 -B -m unittest -v test_runner` with Git for disposable local Git fixtures, including an isolated test-only commit in each temporary directory. These tests create no remotes and never commit to the project. Expect 18 passing and one skipped test without the optional retained XML corpus. Leave TRIPWIRE_RETAINED unset for this self-contained run. The parser checks known pytest and cocotb schemas, rejects inconsistent totals and unknown outcome markers, and requires at least one executed case. A mixed run can include skips. It cannot determine which test names or cases are missing without an external test plan.

## Run against the design

Use a trusted, disposable, clean checkout of `Kanishk234/protocol-emulator-asic` at the commit below, with Git available. Prepare and activate that checkout’s separate Python environment from its `requirements-dev.txt`. Set `TRIPWIRE_ROOT` to the checkout root and `RESULTS_PARENT` to an existing private directory outside **both** checkouts. Use the separate pinned reference, not the branch containing this kit. Choose a fresh output name for each run.

```sh
: "${TRIPWIRE_ROOT:?Set TRIPWIRE_ROOT}" "${RESULTS_PARENT:?Set RESULTS_PARENT}"
python3 -B runner.py --repo "$TRIPWIRE_ROOT" \
  --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b \
  --out "$RESULTS_PARENT/run-001" --lane generator --lane repo-audit
```

This checks generated files and the standalone repository audit, not the full historical CI helper workflow. The runner does not install dependencies. It invokes checkout programs, checks the tracked files and index before and after lanes, and ignores untracked files. It is **not a sandbox**. Make and pytest can write build products. Never share a checkout between concurrent tests.

Additional lanes:

- `capture-oracle` needs the upstream hash-verified captures and working sigrok-cli decoding. Without explicit lane flags the runner includes this check alongside the two above.
- `unit` runs non-slow pytest with six workers, including decoder-dependent tests. Prepare the same captures, pytest-xdist and working sigrok-cli.
- `rtl-top` and `rtl-i2c-peer` require Make, Icarus Verilog, vvp, cocotb-config and sigrok-cli. Keep the pinned cocotb 2.0.1 Python package and simulator runtime aligned. Preserve the design's vendored PS/2 decoder selection.

Inspect each selected lane in `receipt.json`, its log and applicable JUnit output. A successful exit applies to those commands only. Check expected counts and skips separately before accepting a regression. Missing, failed or blocked checks are not passes. Keep all raw results private and outside version control: paths, local tool output and design data can appear in them.

## Optional historical parser controls

To exercise the extra parser test, set `TRIPWIRE_RETAINED` to a private
directory containing the six reference XML files under the following local
aliases. Counts are expected **parser controls**, not current test outcomes.
An intentionally failing historical report tests failure accounting.

| Local XML alias | Cases | Failures |
| --- | ---: | ---: |
| unit-pass.xml | 1265 | 0 |
| helper-one-failure.xml | 694 | 1 |
| decoder-unavailable.xml | 1265 | 82 |
| decoder-partial.xml | 1265 | 18 |
| capture.xml | 3 | 0 |
| lockstep.xml | 1 | 0 |

All six controls expect zero errors and zero skips. Do not commit the reports.

## Exact recorded-capture profiles

For case-complete evidence, use an explicit profile **instead of** selecting
lanes. Legacy invocations (including the default and explicit `--lane` runs)
remain diagnostic: even a successful exit says nothing about which cases
were required. Their receipts always have `exact_cases_qualified: false`.

```sh
python3 -B -m unittest -v test_case_contract
: "${TRIPWIRE_ROOT:?Set TRIPWIRE_ROOT}" "${RESULTS_PARENT:?Set RESULTS_PARENT}"
python3 -B runner.py --repo "$TRIPWIRE_ROOT" \
  --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b \
  --out "$RESULTS_PARENT/exact-001" --profile smoke-exact
```

- `capture-exact` requires exactly the UART, I2C and SPI parameters in the
  pinned capture replay module. The list in [capture-exact.json](capture-exact.json)
  comes from the reference test source, **not** from the output being checked.
  The decoder is compared to the software chip model. These are not RTL tests.
- `smoke-exact` also requires generator consistency and standalone repo audit
  (command checks, not extra simulated cases). Neither profile exercises the
  full software, RTL, formal or physical suites.
- Use a trusted Linux environment outside the disposable reference checkout:
  Python 3.11, pytest 8.4.2, PyYAML 6.0.3, working sigrok-cli 0.7.2 and the
  three upstream recordings under `build/captures`. Use absolute PATH entries.
  Remove inherited pytest, cocotb, Make and Python selection overrides first;
  even empty override values can block a run. Use a clean reference (no
  untracked code, masked index entries, untracked nonignored inputs or
  redirected recordings). Keep the output parent private and outside the kit,
  the reference and the toolchain.
- The runner checks the profile, pin, tree, source and recording hashes plus
  tool versions, uses a small child environment, and disables pytest plugin
  autoload. It grades a fresh per-run named suite, validates counters and
  compares full class/name pairs including parameters. Order does not matter;
  duplicates, extras, omissions, skips (including xfail), errors and failures
  are unacceptable. No skips are allowed. A nonzero exit cannot be rescued
  by passing XML. If parseable, failed cases are retained for diagnosis.
- Require **all** of exit 0, final receipt status `pass`, the requested
  profile and `exact_cases_qualified: true`. Inspect `required_lanes`,
  `required_cases`, `allowed_skips`, `tools` and the capture lane's
  `case_check` and XML SHA-256. Any missing final receipt is incomplete.
  Exit 1 indicates an incomplete run; 2 indicates a block or CLI error.
  Use a fresh output directory on retry.
- Trust boundary: this catches accidental selection, stale evidence and input
  drift. It is **not** a sandbox, secure artifact attestation or proof that
  local executables, plugins, Git configuration and decoder libraries are
  trustworthy. The launcher checksum covers the selected file, not arbitrary
  dependencies behind it. Do not publish logs, recordings or raw receipts.

## Unified fast profile

`fast-exact` runs the same three checks as `smoke-exact`, then invokes the
existing [strict v2 fabric replay](real_trace/README.md). Use that page's
**exact** installed versions (including the Verilator revision), a clean
reference, the same offline recordings, and simple absolute paths without
spaces. Use the venv interpreter, with cocotb-config alongside it. The
profile does not install any tools or run CI.

```sh
: "${ICARUS_BIN_DIR:?}" "${VERILATOR_BIN_DIR:?}" "${VENV:?}"
export ICARUS_BIN_DIR VERILATOR_BIN_DIR
"$VENV/bin/python" -B -m unittest -v test_fast_profile
"$VENV/bin/python" -B runner.py --profile fast-exact --repo "$TRIPWIRE_ROOT" \
  --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b --out "$RESULTS_PARENT/fast-001"
```

Read `summary.txt` for progress and `receipt.json` for the final decision.
A missing simulator prerequisite can leave three passing lanes alongside
a blocked fabric lane (overall incomplete). An interrupted run, stale or
nested-only fabric receipt, timeout or nonzero exit does not qualify.
The aggregate requires the terminal `fabric/receipt.json` **and** its
hash-bound replay. It checks exact backend names, tool and observer
identities, capture and replay inputs, checkout and output references,
and both XML cases (one per RTL backend, seed 4194304, 1660 ns each).
The frozen sample and grade hashes are from a separate successful strict
v2 run against the same pin, not learned during the current run.

Expect six distinct HOST_IN schedules checked three ways (tripsim, Icarus,
Verilator), **not** eighteen distinct schedules. The unit and full-chip
lanes remain not-run. This profile is not an overall regression verdict.

## Exact non-slow software regression

`reg-exact` runs all of `fast-exact` first. **All** fast lanes, including
three actual independent decoder comparisons, must pass before the unit
command may start. Use the same authorized environment plus pytest-xdist
3.8.0 and Hypothesis 6.168.1, with six available local worker slots:

```sh
"$VENV/bin/python" -B -m unittest -v test_reg_profile
"$VENV/bin/python" -B runner.py --profile reg-exact --repo "$TRIPWIRE_ROOT" \
  --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b --out "$RESULTS_PARENT/reg-001"
```

The additional `unit` lane runs `tools` with `-m 'not slow'` and a
1,000-second timeout. Pytest plugin autoload is disabled, xdist and
Hypothesis explicitly enabled. Use the repo's pinned vendored PS/2 decoder.
The result requires **1,265 unique passing pairs, zero skipped**. The three
recording cases are part of the 1,265 and repeated as a prerequisite; they
are not three additional unique cases. Top-level RTL and I²C peer lanes
are still **not run**. This profile is not the full CI, slow-test suite,
formal suite, timing, layout, coverage or sign-off flow.

[unit-cases.json](unit-cases.json) is an independently collected source
inventory, not a list learned from passing XML. At the design pin, collect
`tools` using pytest 8.4.2 with `--collect-only -m 'not slow'`. Require
55 test files and 1,270 discovered cases, of which only the five slow tests
named in `unit.excluded_slow` are deselected. Normalize each node ID with
pytest's JUnit address mapping, joining module and class components with
dots and keeping the full parameterized name as the second element. Sort
pairs lexicographically. SHA-256 of this compact ASCII JSON (no spaces
between tokens and no terminal LF) must match `unit.canonical_sha256`.
The line-oriented JSON file has a separate byte hash. Changing the roster
or the profile requires review, not an automatic refresh after a failure.

Check `unit_expected`, `unit_suite`, `lanes.unit.case_check`, XML digest,
exit code and final aggregate status in `receipt.json`. The summary shows
the passed and listed counts; inspect the JSON before accepting them. If a
fast prerequisite fails, the unit lane stays `not-run`. A matching collection
count alone cannot detect missing decoders, skipped tests or substitutions.

## Bounded top-level and independent-peer RTL profile

`rtl-exact` is a **separate** Icarus profile, not an extension of the
1,265-case software run. Use the same isolated reference, recordings,
decoder and clean environment as for `smoke-exact`. The private output
filesystem must allow the generated decoder observer to execute. Use
simple absolute paths (no spaces), GNU Make, a Python 3.11.18 venv with
cocotb 2.0.1 and its cocotb-config, and Icarus plus vvp 12.0 stable.
It does not require Verilator, a PDK, a gate netlist or a network login.

```sh
: "${VENV:?}" "${ICARUS_BIN_DIR:?}" "${TRIPWIRE_ROOT:?}" "${RESULTS_PARENT:?}"
export ICARUS_BIN_DIR
"$VENV/bin/python" -B -m unittest -v test_rtl_profile
"$VENV/bin/python" -B runner.py --profile rtl-exact --repo "$TRIPWIRE_ROOT" \
  --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b --out "$RESULTS_PARENT/rtl-001"
```

The runner first requires the complete decoder smoke profile. Then it
runs two independent lanes **serially**, each with its own 650-second
budget and its own fresh private copy of the relevant tracked source
roots. It checks the source bytes against the pinned Git blobs, forces
`GATES=no`, and executes the original Makefiles, testbenches, firmware
and behavioral SRAM models without changing them.

- `rtl-top`: three `test` cases at the Tiny Tapeout ports (UART transmit,
  SPI controller, I²C controller). Require 12 decoder calls: three UART,
  six SPI (two directions at each period), three I²C.
- `rtl-i2c-peer`: two `test_i2c_peer` cases with the vendored independent
  controller (EEPROM and guard). Each runs prescales 31 and 11, including
  address NACK, readback, wrap and clock checks. Require four I²C decodes.

Inspect `summary.txt` and the terminal `receipt.json` as above. The exact
profile checks case class, name, file, fixed seed 4194304 and expected
simulated nanoseconds; no failed, skipped, duplicate or extra cases.
Simulated durations are regression controls, not frequency or timing
closure. The decoder observer forwards stdout and exit status and records
the actual argument sequence, byte counts and digests. A decoder bypass
or empty output cannot qualify. The observer requires separate input traces
for the three settings of each top-level protocol, a shared input per SPI
MOSI/MISO pair, and distinct prescale inputs per peer program. Repeated
payloads may legitimately produce identical decoder outputs. The original
tests check decoded contents.

The two RTL lanes are siblings: if one fails after smoke, the other can
still diagnose its own behavior, but the overall profile cannot pass.
Keep the entire output tree private: it includes local source copies with
their own licensing terms, waveforms, build products, command paths,
raw JUnit, logs and decoder receipts. These five tests are not the larger
chip suite, protocol compliance certification, exhaustive functional
coverage, a gate replay, or physical sign-off.

### Private decoder retention and replay

On `rtl-exact`, every sigrok invocation now preserves its VCD **before**
the upstream test reuses the filename. The private output root must be
outside both checkouts. Within each lane:

- `decoder.jsonl` lists the original arguments, byte counts, SHA-256
  digests, launcher digest and return code, one line per call.
- `decoder-blobs/<input_sha256>.vcd` and
  `decoder-blobs/<output_sha256>.stdout` preserve the exact bytes.
  Identical inputs and payloads share files; they still require distinct
  records and separate replay. Blob directories are owner-only and files
  are owner-read-only.
- The runner requires **all** expected successful invocations before
  replay. It rejects missing, redirected, unexpected, oversized or
  changed artifacts. It reruns the selected local decoder once per row
  using the preserved VCD and compares stdout byte for byte. Only the
  input pathname changes; no simulation, network or downloads are needed
  for this internal replay step. The aggregate lane's `decoder_archive`
  records replay count, distinct VCDs, retained bytes, ledger and inventory
  hashes. Expect 12 top and 4 peer replays; these are decoder checks, not
  additional RTL scenarios or an independent protocol implementation.

The serial observer caps each input and stdout at 64 KiB and each lane
at 12 records of at most 2 KiB each. At most 1.5 MiB of decoder blobs
per lane before deduplication, exclusive of ordinary simulator build
products and logs. Original decoder timeout: 45 seconds per call within
the Make lane budget. Subsequent replay: 5 seconds per call. Treat the
directory as private local evidence. Do not check in, share or run
external decoder ledgers. Hashes alone are not authentication.

## Opt-in formal evidence review (no solvers)

This separate CLI checks two trusted, privately retained bundles against
**previously recorded external SHA-256 values of their respective seal.txt
files**. It does not run the commands in them or generate a new proof.
Use Python 3.11+, Linux, an idle trusted kit and local paths without
symlinks. Evidence is private and not distributed with the kit.

    set -- --bitsync "$BITSYNC_BUNDLE" --bitsync-seal "$BITSYNC_SEAL" \
           --lean "$LEAN_BUNDLE" --lean-seal "$LEAN_SEAL"
    python3 -B formal_evidence.py --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b "$@"
    python3 -B exercise_formal.py "$@"

Read JSON on stdout, concise status on stderr. A match of **both** is
required for exit zero. Omit an entire pair for a not-run lane. A missing
seal, missing proof input or mismatch blocks that lane; independent results
remain visible. Never regenerate a trust anchor from untrusted evidence.
The controls use private temporary copies for mutations and require both
bundles. Keep any redirected reports outside the repository.

- **BITSYNC** expects the pinned design files under design/, inputs.sha256,
  source_status, provenance.log, driver exits and cone/, integration/ and
  merged/ result.json files. Retain full SBY task directories and sibling
  logs. The checker verifies the exact 235-file source manifest, scope,
  provenance and tool metadata, receipt task roster, engine logs, terminal
  markers and VCD byte digests. Static claim digests are SHA-256 of compact,
  sorted JSON for the receipt minus the task groups listed in PLAN. Seven
  scoped ABC PDR proofs, three Z3 reachability tasks (12 individual cover
  goals) and seven intended failures including a historical negative control
  are distinct. The six-goal task prints only five in the console; require
  its full PASS marker, engine events and six VCDs including the step-8
  goal. The integration proof assumes static configuration and correspondence
  after reset. The producer-cone proof is not the entire engine.
- **Lean TX** expects the current run under base/build/formal_lean_disabled_state,
  its five source files under base/, provenance.log and fresh.exit. The
  [lean reviewer](lean_tx/README.md) checks one ABC PDR proof under its own
  reset/parameter conditions, two cover goals and three expected failures.
  This is not an archival coverage update.
- The supplied commit is checked against the recorded commit, tree and
  selected input bytes, not a live Git HEAD. Only the formal evidence above
  is reviewed, not unrelated files listed in the outer seals, YW sidecars,
  other coverage, proof intermediates or design revisions. Trust the prior
  reviewer, toolchain and externally retained seals: this is not a signature,
  sandbox, gate for arbitrary third-party inputs, cross-host confirmation,
  whole-chip verification or physical sign-off.

This two-lane wrapper also requires the reviewed local lean adapter and
**all 29 original standalone engine logs**, not just SBY transcripts.
The BITSYNC root contains 17 task-relative engine_0/logfile.txt plus
seven engine_0/logfile2.txt files for Yices counterexample replays.
Lean TX has five engine_0/logfile.txt files relative to its formal run
directory. These are the accepted runs only: the wrapper checks each
raw stream and its terminal record against the ordered SBY engine
messages, then checks the exact lane map of relative path to file SHA-256
(using Python json.dumps(mapping, sort_keys=True).encode()). Sidecar
timing text is part of this exact pin. A new run may therefore need
review even when semantically equivalent. This extra check belongs to
the combined wrapper, not the standalone lean adapter. It does not
interpret or rerun commands printed by the solver. The exercise removes
all 29 logs one at a time in private copies and mutates a complete
re-sealed transcript chain. Run only from the reviewed source kit, with
the bundled lean_tx/review.py and no stale Python module caches.

## Read-only readiness snapshot

See [READINESS.md](READINESS.md) for a single opt-in command that checks an
approved pair of logical archives and one combined formal report. A passing
bounded gate is not a passing full suite. No physical, timing, power or
sign-off admission, no automatic test launches, and no CI changes.

## Verilator peer and stock top diagnostic

The two separate opt-in profiles below reuse the fixed Icarus case identities,
seed and expected case durations, never its results. Each runs fresh decoder
smoke, then **only** its named lane, with the RTL source and decoder checks
above. The other lane stays not-run. They do not change the registered
readiness snapshot or replace either Icarus case set.

Set VERILATOR_BIN_DIR to the absolute bin directory of the reviewed OSS CAD
Suite package, with GNU Make and g++ available. Use the rtl-exact prerequisites
above except Icarus/vvp. This targets Verilator 5.049 devel rev
v5.048-343-g276f2f344 (mod). The launcher, shell wrapper and native compiler
file hashes in rtl_contract.py are mandatory, not a portability claim or
a digest of every support file. Use the same trusted Linux tool installation;
do not override compiler, simulator, cocotb or Make settings.

    export VERILATOR_BIN_DIR
    "$VENV/bin/python" -B runner.py --profile rtl-verilator-peer --repo "$TRIPWIRE_ROOT" \
      --commit 8d2a95c3ae624690077c06562ee2ba42d78a7b0b --out "$RESULTS_PARENT/v-peer-001"

- **rtl-verilator-peer**: both independent-controller EEPROM programs and
  four decoder calls. The existing chip Makefile supplies --timing and
  -Wno-fatal. Inspect compiler warnings even when tests pass.
- **rtl-verilator-top**: diagnostic only. To reproduce, substitute this
  profile and a new output directory. The stock test/Makefile omits the
  SRAM delay option; expect NEEDTIMINGOPT before any DUT case, a failed
  Make lane and a nonzero runner exit. A separate timing-only diagnostic
  also exits on width and UNOPTFLAT warnings. No warning suppression or
  timing override is added here. This is **not** a top-level Verilator pass
  or proof of a functional failure.

Decoder VCDs record bench-selected bus signals, not every internal net.
Matching observations are not formal equivalence, complete waveform equality,
lint closure, SDF annotation or physical timing evidence.

## Suite entry point v1

From this directory, use the Python interpreter from the venv of a **separate**
disposable design checkout at `8d2a95c3ae624690077c06562ee2ba42d78a7b0b`.
The published runner base is `905508c293cb620b6443f462c261f157324c5432`.
Planning (the default) only reads the shipped contracts. It starts no tools,
builds, simulator, network call, or output directory.

```sh
"$VENV/bin/python" -B suite.py                    # fast plan, JSON to stdout
"$VENV/bin/python" -B suite.py plan --profile regression
"$VENV/bin/python" -B suite.py plan --profile stress
"$VENV/bin/python" -B -m unittest -v test_suite
mkdir -m 700 "$RESULTS_PARENT"
"$VENV/bin/python" -B suite.py run --profile smoke \
  --repo "$TRIPWIRE_ROOT" --out "$RESULTS_PARENT/smoke-001"
```

Set `VENV`, `TRIPWIRE_ROOT` and `RESULTS_PARENT` to absolute paths; use an existing
private output parent if already prepared. Use a fresh output for each attempt,
and do not run two profiles against the same checkout concurrently.

| Profile | Entry point and acceptance |
| --- | --- |
| `smoke` | Stock generator check + standalone repository audit commands only. No capture/model/RTL cases; not the historical-fixture repo-audit batch. |
| `fast` | Stock `fast-exact`: generator/audit, exact three recorded captures, and strict six directed fabric schedules on tripsim, Icarus and Verilator. Same tool/recording prerequisites as above. |
| `regression` | Stock `reg-exact`: fast scope and exact 1,265 non-slow software case roster (five named slow cases excluded; not skipped). Not RTL regression. |
| `rtl` | Stock `rtl-exact`: capture prerequisites, three Icarus top cases and two independent I²C peer cases; functional RTL only. |
| `verilator-top`, `verilator-peer` | Separate stock profiles limited to the respective Verilator top or peer target; use exact tools above. |
| `stress` | Machine-readable 20-seed evidence-family roster; no portable native launch. Explicit `run` is blocked, starts no child and returns 2. Never equivalent to the separate official 20 × 5M campaign. |

Run profiles only on Linux from the trusted venv; plan does not require
native dependencies. When installed dependencies or captures do not qualify,
the stock preflight is authoritative. Missing prerequisites are blocked, not
skips. Formal proof, full-chip equivalence, whole design coverage, gate-level
timing, physical signoff and workload power are not claimed by any profile.

Use `suite.json` for grading, `stock/receipt.json` and the per-lane output
for diagnosis. RTL acceptance rechecks the retained decoder ledger, bounded blobs, and copied source; it does not rerun the decoder. The outer result never accepts pre-existing output, a nonzero
child as a pass, or absent, stale, duplicate or cross-lane evidence. Any
external interruption without a final result remains unverified. Exit 0:
requested scope passed; 1: test failure or timeout; 2: explicit block or CLI
misuse; 3: unverified. A smoke pass is **not** an exact-case pass. The stock
runner owns the profile lane timeouts and isolation of each process group.
Use this with trusted design/tool checkouts, not as a sandbox or signed proof.
Keep raw output outside version control. No team push is part of this command.

## Opt-in digital gaps

See [DIGITAL_GAPS.md](DIGITAL_GAPS.md) for the separate cloud replay of the mixed, warm I²C, and SRAM return cases. The default suite and CI do not run them.

## Scoped coverage evidence

See [COVERAGE_MAP.md](COVERAGE_MAP.md) for the separate read-only map, explicit claim denominator, and archive admission limits.
