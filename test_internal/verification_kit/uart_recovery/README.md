# UART overrun and recovery: opt-in component regression

**Question:** If a blocking consumer takes a pending frame on the same clock
as the next offer, can the receiver accept the new frame? No. A take only
frees the producer for a later clock (registered release). This fixture
checks which byte is lost, how the flag behaves and whether traffic resumes.

## Run privately on Linux

Use two separate checkouts. Keep this folder on the team branch. Set
`TRIPWIRE_ROOT` to a pristine, detached LF checkout of logical revision
`8d2a95c3ae624690077c06562ee2ba42d78a7b0b`, **including no ignored files**.
Use a separate Python 3.11.18 environment with the pinned requirements-dev.txt
(including cocotb 2.0.1). Use GNU Make, coreutils including timeout, Git, a C++
toolchain, Icarus 12.0 stable and Verilator 5.049 devel (OSS CAD Suite
20260629). Only these simulator versions and exact output formats were
qualified. Use system Git and native build tools. Invoke Python directly
from the environment; do not use bundled EDA Python or Python optimization.
Use trusted local paths containing only letters, digits, / _ . + and -.
Set `ICARUS_BIN_DIR` to the folder with iverilog and vvp and
`VERILATOR_BIN_DIR` to the folder with verilator. No fetching, CI or paid service.

From the team root in Bash, with these variables set:

    kit=test_internal/verification_kit/uart_recovery
    work=$(mktemp -d)
    python -B "$kit/run.py" --repo "$TRIPWIRE_ROOT" --out "$work/run" \
        --icarus-bin "$ICARUS_BIN_DIR" --verilator-bin "$VERILATOR_BIN_DIR"

Keep the printed receipt SHA-256 with the run record, separately from the bundle.
Later put that value in `SEAL` and recheck the same files without running a DUT:

    python -B "$kit/run.py" --repo "$TRIPWIRE_ROOT" --out "$work/run" --replay-sha256 "$SEAL"

The new output directory must not exist and must be outside both checkouts.
Each backend gets one Make job, a 130-second timeout and 5-second kill grace.
A nonzero exit, a missing receipt or a mismatch is not a pass. Inspect
the private backend run.log on failure. A tool or format mismatch is not
itself evidence of an RTL defect. Never check in the output directory, generated
testbench, commands, logs, traces or local paths. Use an indexed patch:
the parent kit intentionally ignores new files by default.

## What is checked

The upstream pin testbench is adapted **only in scratch**, replacing its
stand-in producer and subscriber with native trw_chan_prod and a single
trw_chan_port (N=1, blocking, DATA only). PinTb drives the actual pin
configuration and a repository UART peer. The independent frozen oracle
checks each bit and each completed word including the word on rejection.
It also checks token identity, port availability, sequence state, overrun,
clears and recovery. The port's tap-drop count must stay zero: loss is
at pin RX. No full fabric, actual lane, firmware drain or host bridge is
modeled. This is not a top-level, baud-tolerance or silicon measurement.

FULL=1, FRAC=8, 50 MHz, 1 Mbaud 8N1, one phase. Four frames A5 00 FF 5A
(raw DATA 34A 200 3FE 2B4 hex) at offer clocks 677, 1177, 1677, 2177.
Clock n samples the settled falling-edge values before the consuming rising
edge; its registered effects are visible at n+1. Second load to take:

| Clocks | Take | Expected deliveries | OVERRUN interval |
|---:|---:|---|---|
| 1 | 1178 | A5 00 FF 5A | never |
| 499 | 1676 | A5 00 FF 5A | never |
| 500 | 1677 | A5 00 5A | [1678,1711), set beats simultaneous clear |
| 512 | 1689 | A5 00 5A | [1678,2201), 5A taken before clear |

Both backends must match the exact four case identities, seed, runtime,
29 signals across 9,600 samples each, and the raw ASCII VCD (the inherited
filename is tb_pin.fst). The 12 directed negative controls corrupt copies
of observations in memory, not RTL. SHA-256 binds scripts, input files,
generated harness and retained artifacts. The tool hashes cover selected
entry points, not all transitive dependencies. Replay assumes a trusted
idle local run and separately kept digest, not authenticity or freshness.
