# Current-commit digital regressions and frozen qualification

Hosted results: both backends passed [run 49726969187](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49726969187)
at source `0657108`. The [longer UART host-service regression](P1_UART_BOUNDED_HOST_SERVICE.md)
is a separate opt-in test; the automatic run does not select it. See
[development status](../BRANCH_STATUS.md) for evidence and open checks.

The **Current digital regression** workflow on `tripwire-aditya` runs directed
RTL simulations on the commit being checked. It supplements the existing
`unit` and `formal` workflows. It does not change either experimental RTL
default or the official template jobs.

| Check | Question answered |
| --- | --- |
| Current digital regression | Does the checked-out RTL pass the selected default smoke and P1/P2/P3/P6 regressions under Icarus and Verilator? |
| Frozen verification kit replay | Can we reproduce evidence at the exact pinned baseline? |
| Channel and RX formal controls | Do the stated model properties hold, and do the deliberately faulty scratch copies produce actual counterexamples? |
| Repository qualified-input audit | Do tracked physical inputs still match the historical routed candidate inventory? |
| Cold I²C proof dependency guard | Do the proof inputs still match the fingerprinted input bundle? |

Start with the new job summary, then open its per-simulator receipt and logs.
A failed test names the failing case. A skipped or missing case cannot make
its lane green. A timeout or setup error is not an RTL counterexample.

The old physical audit and cold proof job remain unchanged. On the P6 base
`2f7916e14d8493545eeae461245fb5d228c1a670`, they reject changed inputs
(`src/trw_chan_prod.v` and `src/trw_pin_unit.v`, respectively) before
qualifying anything. That does not say those inputs are broken; it says the
old evidence does not cover those bytes. Do not update the recorded digests
without rebuilding and reviewing the corresponding evidence. No routed or
whole-chip signoff is claimed here. Current simulation status does not
override any separately configured merge requirements.

The channel and pin-RX formal mutation controls now identify the default
producer's load arm using its full context; an optional tail assignment
cannot accidentally be changed. Missing or ambiguous anchors still stop
the run. No design or proof property was changed.

## Reproduce locally

With the project virtual environment active and the simulator on PATH:

```sh
python -m pytest -q scripts/ci/test_current_digital.py
python scripts/ci/current_digital.py --simulator icarus --output /tmp/trw-current-icarus
python scripts/ci/current_digital.py --simulator verilator --output /tmp/trw-current-verilator
```

Use fresh output directories. The runner writes per-case JUnit results and a
summary, then discards temporary simulator builds. For CI, `--expected-commit`
requires a clean checkout of that Git SHA and runs all lanes. Checking a
working copy locally does not generate a GitHub Actions receipt.

## Local validation before publication

The selected jobs passed on Icarus 12.0 and Verilator 5.049 with cocotb 2.0.1
and seed 4194304. These are 26 case executions across six lanes, repeated
on each simulator for this comparison:

| Lane | Icarus | Verilator |
| --- | ---: | ---: |
| Default chip and P1 rolling UART | 10/10 | 10/10 |
| P2 and P6 explicitly off | 3/3 | 3/3 |
| P2 on | 2/2 | 2/2 |
| P3 reader delivery | 8/8 | 8/8 |
| P6 on | 2/2 | 2/2 |
| P6 lost delimiter | 1/1 | 1/1 |

The final Icarus runner was exercised in individual lanes with conflicting
inherited settings to verify those overrides do not select the wrong tests
or RTL; the final Verilator run used the full sequential entry point.
The off cases check the documented off behavior, including the known legacy
boundary, rather than claiming that the fix is enabled by default.
The workflow syntax and shell steps were checked locally. This section records the local pre-publication run; the hosted result is linked above.
