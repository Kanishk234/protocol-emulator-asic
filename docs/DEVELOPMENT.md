# Development guide

Run these commands from the repository root. Development uses Ubuntu under WSL
and Python 3.11 or later. No board is needed for simulation or ASIC hardening.

## Choose a test entry point

- [Pinned verification kit](../test_internal/verification_kit/README.md) for exact reference replay.
- [Current RTL digital matrix](reports/CURRENT_DIGITAL_CI.md) for current-commit directed checks.
- [Opt-in UART host-service test](reports/P1_UART_BOUNDED_HOST_SERVICE.md) for the longer correctness and overload cases.

The pinned handoff was qualified on Linux, not native Windows. Use the
[branch status](BRANCH_STATUS.md) to tell the digital evidence from physical
qualification.

## Environment

Install Git, Make, Python with venv support, Icarus Verilog and sigrok-cli.
Verilator and Yosys are also required for the complete local checks. The
Verilator cocotb path needs version 5.036 or newer; our unit workflow pins an
OSS CAD Suite release. Our CI definitions record the tools used for each run.

```sh
scripts/setup_venv.sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
```

The last command assumes the OSS CAD Suite is installed at that location.
Appending it preserves the system Icarus used by the RTL CI job. Check your
environment with `iverilog -V`, `verilator --version` and `yosys -V`.
Always activate the project venv before Python, pip, pytest or cocotb commands.

## Compile an example

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
```

The JSON contains the firmware image; the report lists resource use and
diagnostics. This command does not program a board or run a simulation.
See [the firmware examples](../programs/README.md) and the CLI's `--help` for
parameters and optional analysis inputs. Conditional timing and service reports
depend on their stated assumptions; a successful compile alone is not protocol
verification.

The compiler is `tools/tripc`; the independent simulator is the Python library
`tools/tripsim`. Tests and kernel examples show how to drive that library.
The host library in `tools/host` constructs register accesses and load sequences;
an actual board still needs a transport that sends those accesses over SPI.

### Required multicast readers

`connect L0.I0 <- HOST_IN require_delivery` explicitly marks a subscriber
that must receive every admitted token. The compiler rejects a tap, tag
filter, or second binding for that port. It emits the existing blocking
configuration, so no firmware image format or RTL changes are needed.
Leave observers as `tap` if they may miss tokens.
A tap can sample the same word on the same edge as a blocking reader,
but never holds a producer for itself. Its per-port 8-bit DROPPED counter
reports overwritten, matching unread tokens, saturates at 255, and is
not a replay log. A new miss takes precedence over a simultaneous clear.
Use a separate queue only for a reader with a real requirement for
complete delivery without stalling the fast path; size it against a
bounded service stall and specify what happens on overflow.
For example, the UART bridge capture program leaves both HOST_OUT and
L1.I0 blocking on L0.O1: keeping capture complete through host stalls
without pausing forwarding is not an established requirement. The rolling
UART SRAM capture is a separate host-service mechanism, not a generic
per-reader fabric queue.

This only keeps an admitted token pending for the required reader while
the binding is unchanged and the fabric is not reset. It can backpressure
the producer; a source that cannot wait may still report an overrun.
Use producer admission checks separately from the best-effort reader's
saturating DROPPED count. A compile does not prove reader service or
end-to-end delivery.

## Choose the right check

| Purpose | Command |
|---|---|
| Generated encodings are current | `python tools/gen/gen.py --check` |
| Model, compiler and kernel tests used on pushes | `python -m pytest -q -n auto -m 'not slow'` |
| One internal block, such as the host | `make -C test_internal/host` |
| All ordinary internal RTL suites | `make -C test_internal` |
| Official-style top-port RTL tests | `make -C test` |
| One-million-clock RTL/model comparison | `make -C test_internal l2` |
| Local lint, synthesis sanity and complete simulation checks | `scripts/check_all.sh` |
| Qualified inputs, links, source lists and official workflow checks | `python scripts/ci/repo_audit.py` |

The complete checks include slow simulations and can take a long time.
The internal Makefile defaults to Icarus. `SIM=verilator` selects Verilator;
cocotb 2 needs a sufficiently recent version, as pinned in our unit workflow.
Do not treat a selected test run as a full regression.

Tests requiring sigrok must actually decode their captures. An empty decode is
a failure to investigate, including possible local decoder/environment issues.
Do not disable decoding to obtain a passing result.

## Gate-level simulation

The official `gds` workflow runs three top-port tests against the hardened
netlist. The manual replay workflows run the larger protocol and showcase suites
with the exact source revision, PDK models and Tiny Tapeout Icarus 13.

For the current qualified netlist, select its recorded PDK explicitly:

```sh
PDK_REV=e73adb4045731ddec21634146d536380057f6a26 \
  scripts/gl_local.sh /path/to/tt_um_tripwire.nl.v
```

The helper downloads/cache-matches its requested models. Its default revision
belongs to the older Phase 2 baseline; it is not an automatic selector for any
netlist. For another official submission, use the revision in its `pdk.json`.
With no netlist argument the helper synthesizes a smoke-test netlist, which
provides no placement, routing or extracted timing result.

Functional gate-level simulation and static timing analysis answer different
questions. Our routed replays have no SDF annotation. The official flow and
read-only extracted audit supply the timing evidence.

## CI helper tests

Some retained staging tests intentionally reproduce an older candidate. They
need an immutable historical source tree, not patches applied to today's RTL:

```sh
git worktree add --detach /tmp/tripwire-historical-ci \
  fc1e7a15bc669505062754cd57a57c519b94d02e
TRIPWIRE_HISTORICAL_ROOT=/tmp/tripwire-historical-ci \
  PYTHONPATH=scripts/ci python -m pytest -q scripts/ci
```

Use an unused destination path, or reuse an existing checkout at exactly that
revision. The repository audit still checks the current tree before historical
fixtures are used. See [the script map](../scripts/README.md) for maintained and
diagnostic entry points.

## Changes and evidence

The hardware contract is [ARCHITECTURE.md](design/ARCHITECTURE.md); encodings
come from `spec/tripwire.yaml`. Regenerate generated files rather than editing
them. Model and RTL implementations remain independent. Tests may compare both.

The qualified RTL, macro views and physical config are hash-bound. A hardware or
physical-config change needs the project's decision and requalification process.
Formatting or moving these inputs would also change their hashes, so do not
include them in a general cleanup.

Keep raw logs, waveforms, netlists and build output out of commits. Use CI
artifacts for those files and compact, source-bound receipts for reported results.
Explain a result's tested scope and limits in [CLAIMS.md](CLAIMS.md). Record bugs
and decisions in their respective ledgers.

The four official workflow job definitions are preserved. Add project-specific
automation separately. See [physical design and CI](design/PHYSICAL_DESIGN_AND_CI.md)
for the current flow and freeze procedure.
