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
