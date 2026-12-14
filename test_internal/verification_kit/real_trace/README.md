# Strict v2 fabric replay

Run the same six directed channel cases on the standalone tripsim model, Icarus
and Verilator. The observer samples actual pre/post-edge state; the grader
checks a fixed event ledger and requires all three backends to agree.
This is one producer (HOST_IN), two subscribers and ten cycles per case.
It is not a chip benchmark, BER estimate, timing or power result, or signoff.

The producer offers two words at clocks 0 and 4 without retry. The fast
blocking subscriber requests at 2 and 6. The late subscriber is blocking or
a tap, requesting first at 3, 4 or 8 and again at 8 (once if coincident).
A rejected offer is not a tap miss. Delivery loss is missed tap deliveries
divided by all subscriber opportunities on accepted words. Latency excludes
misses. The frozen oracle is authored test input, not a captured waveform.

## Prerequisites

Use a clean Linux shell and a **separate, unmodified** checkout of
`Kanishk234/protocol-emulator-asic` at
`8d2a95c3ae624690077c06562ee2ba42d78a7b0b` (tree
`c657c98848beaa93804d342a75cbf05d654f9a96`). It provides tripsim,
tripwire_spec, the channel harness, Makefile and Verilog. The checkout
containing this added kit is not the pinned design checkout. Do not repoint
the pin to a branch tip or copy this kit into the reference checkout.
Do not set PYTHONPATH, PYTHONOPTIMIZE, custom make flags, simulation
overrides or CAD-suite activation in the shell. Use simple paths without
spaces or shell metacharacters. Keep the following absolute paths local:

- TRIPWIRE_ROOT: root of the clean design checkout.
- VENV: separate CPython 3.11.18 environment with the project's developer
  dependencies, cocotb 2.0.1 and its cocotb-config in the venv bin directory.
- ICARUS_BIN_DIR: directory containing working iverilog and vvp 12.0 stable.
- VERILATOR_BIN_DIR: OSS CAD Suite Verilator 5.049 devel binary directory
  (tested revision v5.048-343-g276f2f344). Both embedded Python runtimes
  must match VENV. Select the venv first, not the suite's bundled cocotb.
- OUT: fresh private output directory outside both checkouts.

Git, GNU Make, GNU timeout, a C++ build toolchain and simulator prerequisites
must already work. The kit also needs its sibling `../metrics/trace_metrics.py`
(SHA-256 `72e4ef5fb07cc7f6db13faeebefe0389a544d2a3879d6bfe46641cca455baf43`).
The scripts do not download or install anything. The tests create temporary
fixtures under v2, so the kit checkout must be writable.

## Run from real_trace

Use only the v2 wrapper for qualification. The parent run.py is its required
acquisition helper, not a separate acceptable result.

```sh
set -eu
: "${TRIPWIRE_ROOT:?}" "${VENV:?}" "${ICARUS_BIN_DIR:?}" "${VERILATOR_BIN_DIR:?}" "${OUT:?}"
export TRIPWIRE_ROOT VENV ICARUS_BIN_DIR VERILATOR_BIN_DIR OUT
export PATH="$VENV/bin:$VERILATOR_BIN_DIR:$PATH"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 GIT_NO_REPLACE_OBJECTS=1
test "$(git -C "$TRIPWIRE_ROOT" rev-parse HEAD)" = 8d2a95c3ae624690077c06562ee2ba42d78a7b0b
test "$(git -C "$TRIPWIRE_ROOT" rev-parse 'HEAD^{tree}')" = c657c98848beaa93804d342a75cbf05d654f9a96
test -z "$(git -C "$TRIPWIRE_ROOT" status --porcelain)"
"$VENV/bin/python" -B -m unittest -v test_fabric_workload v2/test_strict_grade.py
"$VENV/bin/python" -B v2/qualify.py --repo "$TRIPWIRE_ROOT" --out "$OUT"
```

Expect 15 passing tests, no skips, exit 0 and a **top-level** receipt.json
with schema tripwire.fabric.strict-replay.v2, six cases per backend and checked
lanes icarus, tripsim and verilator. A nested replay/receipt.json alone does
not qualify. Check each RTL lane's exit file, runtime, log and results.xml:
one passing observe_native.observe_drained_routes case, seed 4194304,
1660 ns of simulated time. No failed, skipped or extra cases. Compare
the top-level sample and grade digests with an independently retained
baseline before treating an observation as reproduced. This wrapper is for
fresh trusted local runs, not admission of third-party artifacts.
Keep all raw outputs private. Logs, paths, build products and traces do not
belong in either checkout.
