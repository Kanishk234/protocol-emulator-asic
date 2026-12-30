# Development guide

Run the commands from the repository root. Our local development setup uses
Ubuntu 24.04 under WSL. The checks below run on your computer without a board.

Use these versions. Others may not work:

| Tool | Version | Why |
|---|---|---|
| Python | 3.11 or 3.12 | cocotb 2.0.1 and gdstk 0.9.60 do not build on 3.14. On 3.13, numpy is built from source |
| Icarus Verilog | 12 (the one in Ubuntu 24.04) | Versions 13 and 14 reject a name that is used before its declaration, and the frozen RTL has some. Gate-level simulation is the exception: it uses Tiny Tapeout's build of 13 |
| Verilator | 5.049 (OSS CAD Suite 2026-06-29) | 5.036 is the oldest that cocotb 2 accepts. 5.055 rejects the RTL for the same reason as Icarus 13 |

## Environment

On Ubuntu WSL, install the system tools using an account with sudo access.

```sh
sudo apt update
sudo apt install git make g++ python3 python3-venv iverilog sigrok-cli
```

For the full checks, install Verilator and Yosys. The
[unit workflow](../.github/workflows/unit.yaml) uses the
[2026-06-29 OSS CAD Suite release](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2026-06-29).
Extract the Linux bundle to `$HOME/oss-cad-suite`. If you use an
unprivileged environment, make the same tools available on PATH before
running the checks. The [independent review](reports/PHASE6_RELEASE_CANDIDATE.md#independent-reproduction)
records what needed extra setup on a machine without sudo.

```sh
scripts/setup_venv.sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
```

The last command assumes the OSS CAD Suite is installed at that location.
Appending it preserves the system Icarus used by the RTL CI job. Check your
environment with `iverilog -V`, `verilator --version` and `yosys -V`.
The setup needs Python 3.11 to 3.13. Ubuntu 26.04 comes with 3.14. There, install Python 3.12 next to it, for example with
[uv](https://docs.astral.sh/uv/) (`uv python install 3.12`), and run `PYTHON=python3.12 scripts/setup_venv.sh`.
Always activate the project venv before Python, pip, pytest or cocotb commands.

## Compile an example

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
```

The JSON is the firmware image. The report shows resource use and
compiler diagnostics. Run `PYTHONPATH=tools python -m tripc --help`
for compiler options, or try the [SPI and I²C recipes](../programs/RECIPES.md).

To simulate a program, start with the commands in the table below.
The [toolchain guide](guides/toolchain.md) shows how to call the model
directly and how the host library builds SPI load sequences.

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

Some tests replay recordings from real devices. Fetch them once, before the first pytest run:

```sh
PYTHONPATH=tools python -m capture_replay --fetch
```

| Purpose | Command |
|---|---|
| Generated encodings are current | `python tools/gen/gen.py --check` |
| Model, compiler and kernel tests used on pushes | `python -m pytest -q -n auto -m 'not slow'` |
| One internal block, such as the host | `make -C test_internal/host` |
| All ordinary internal RTL suites | `make -C test_internal` |
| Official-style top-port RTL tests | `make -C test` |
| One-million-clock RTL/model comparison, one small program | `make -C test_internal l2` |
| RTL/model comparison on random programs | `make -C test_internal/l2 SIM=verilator COCOTB_TEST_MODULES=test_random_programs RANDOM_SEED=1 RANDOM_EPISODES=10` |
| Local lint, synthesis sanity and complete simulation checks | `scripts/check_all.sh` |
| Qualified inputs, links, source lists and official workflow checks | `python scripts/ci/repo_audit.py` |

For a firmware change, start with a focused simulation of the protocol.
For an RTL change, run the affected internal tests and the top-port suite.
The internal Makefile uses Icarus by default. Set `SIM=verilator` to use
Verilator. Set `IVERILOG_DUMPER=none` if you do not need the waveforms: the
chip-level tests write up to 12 GB.

On a fresh checkout, `scripts/check_all.sh` downloads PDK library data
and checksum-pinned protocol captures. One independent run took about
59 minutes and wrote a 12 GB chip-level waveform. Look for
`check_all: PASS` at the end.
[Fresh-clone evidence](reports/PHASE6_RELEASE_CANDIDATE.md#independent-reproduction)

### Decoder setup

Tests that require sigrok expect a decoded capture. If the decoder
returns no data, check your local decoder setup before rerunning. Use the system `sigrok-cli` on PATH where possible. If your setup needs a
wrapper, preserve caller-supplied decoder search settings. The PS/2
checks set `SIGROKDECODE_DIR` to the reviewed decoder. A wrapper that
overrides it can produce failed decodes even when an ordinary UART
capture works. [Independent review findings](reports/PHASE6_RELEASE_CANDIDATE.md#independent-reproduction)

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
questions. Our routed replays have no SDF annotation, except the six in
[GATE_DELAYS.md](reports/GATE_DELAYS.md). The official flow and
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

## Before sharing a change

Run the checks that cover your change and include the commands and
results in your PR. For encoding changes, edit `spec/tripwire.yaml`,
regenerate the tables, and run the generator check.

The qualification audit hashes the RTL, macro views, and physical config.
Consult the [physical design guide](design/PHYSICAL_DESIGN_AND_CI.md) for
the approval and requalification steps before changing those inputs.
Keep raw logs, waveforms, and netlists in CI artifacts or local build output.
See [Contributing to TRIPWIRE](MAINTAINERS.md) for where to document a fix
or update a claim.
