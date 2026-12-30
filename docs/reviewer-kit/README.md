# TRIPWIRE reviewer kit

[Submission overview](../SUBMISSION.md) ·
[Live concurrent showcase](https://tripwire-ide.netlify.app/?demo=together) ·
[Hardware release v1.1.0](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) ·
[Offline model ZIP](https://github.com/Kanishk234/protocol-emulator-asic/releases/download/v1.1.0/tripwire-reviewer-kit.zip)

## Check our two main proofs in five minutes

Everything that we say about the chip, with its limits and its command, is on one page:
[Verification of v1.1.0, claim by claim](../reports/VERIFICATION_CLOSEOUT.md). Here are the two claims that matter most. You need the
[project venv](../DEVELOPMENT.md#environment) and the OSS CAD Suite on the `PATH`.

**Every lane instruction does what the written specification says, in any program.** A solver compares the lane with a second one that we
wrote from the document. Then it has to find 34 mistakes that we plant.

```sh
python scripts/formal_lane_reference.py
```

It takes about two minutes and ends with `Lane = ISA.md: proven; 34 of 34 planted mistakes found`.

**The gates that we submitted are the same design as the Verilog that we tested.** This takes the netlist from the release and the
functions of its cells from the maker of the chips, and then has to refuse 13 changed netlists.

```sh
mkdir -p build/release && cd build/release
curl -fLo release.zip https://github.com/Kanishk234/protocol-emulator-asic/releases/download/v1.1.0/tripwire-v1.1.0-tt_submission.zip
curl -fLo cells.lib https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib
unzip -jo release.zip '*tt_um_tripwire.v' && cd ../..
python scripts/formal_netlist_equivalence.py build/release/tt_um_tripwire.v build/release/cells.lib
```

It takes about two minutes and ends with `The netlist is the Verilog: PROVEN`. With the same two files, `scripts/gl_replay.sh` plays all 146
recorded chip tests on the gates.

**Would we notice a mistake?** [A computer planted 2,500 faults](../reports/PLANTED_FAULTS.md) at random places. The report says who
noticed them, and which kinds of mistake this cannot show.

## A challenge after the freeze

The [frozen-RTL challenge](../reports/FROZEN_RTL_CHALLENGE.md) adds two
programs after v1.1.0, for PDM microphone capture and BiSS-C position
readout, and tests them against the release's Verilog sources.
It also checks all four cases on the submitted functional gate model.

## Replay an editable session

Download a session and choose **Open file** in [TRIPWIRE IDE](https://tripwire-ide.netlify.app/).
Click **Run**, then inspect **Checks**, **Pin trace**, or **Host tokens**.
From this checkout with the project venv active, replay the same JSON
from a terminal. No board, PDK, or HDL simulator is needed for this step.

| Session | What to look for |
| --- | --- |
| [Concurrent UART and I²C](uart-i2c.json) | UART receives `TRIPWIRE` and replies `tripwire`. The I²C target sees `00 ff 05`, the host gets the three reply bytes `25 4a 6f` after six ACK bits, and both UART directions toggle inside one I²C transaction. |
| [UART framing fault](uart-framing-fault.json) | The peer sends `55 a5 3c` with a bad stop bit on `a5`. The host sees DATA, ERR, DATA. Only `55 3c` are echoed. This preset illustrates how firmware handles a malformed frame. |

```sh
PYTHONPATH=tools python -m tripide --replay docs/reviewer-kit/uart-i2c.json
PYTHONPATH=tools python -m tripide --replay docs/reviewer-kit/uart-framing-fault.json
```

Each command prints JSON with `"passed": true` and a list of expected
and observed outcomes. A failed check exits nonzero. The concurrency
test also delays UART until after the I²C exchange to make sure the
overlap check rejects sequential activity.

```sh
python -m pytest -q tools/tripide/test_experiments.py -k concurrent
```

## A protocol added after v1.0

The [DHT11 target firmware](../../programs/dht11_target.trw) was added
in [06acc788](https://github.com/Kanishk234/protocol-emulator-asic/commit/06acc7880caa9795aff23f32a8a304d107508c25),
after v1.0. That commit added the program without changing RTL or
physical inputs. Follow how the same chip primitives handle a sensor
protocol with no separate clock pin.

1. The pin unit timestamps falling and rising edges on the open-drain
   data wire. The lane saves the edge times.
2. A routine checks how long the wire stayed low. A short pulse leaves
   the target quiet. A valid start schedules the response.
3. The pin unit encodes each reply bit as a short or long pulse. The
   routine supplies humidity, temperature, and their checksum.

```sh
python -m pytest -q tools/kernels/tests/test_dht11_target.py
```

The model test checks that the short start is ignored and independently
decodes all 40 reply bits from the measured pin pulses. The PYNQ-Z2
replay list includes the separate DHT11 recording. The board comparison
replays digital inputs and checks outputs. [Model test](../../tools/kernels/tests/test_dht11_target.py) ·
[PYNQ-Z2 replay scope](../../fpga/pynq-z2/RESULTS.md)

## Check the hardware evidence

The v1.1.0 tag is `a04661389a8c6cf2ca8123534ca801d7d2bfed6d`.
The main-branch hardening run used `cfcc3a0028b63bb73772789efd6fd0eca900fa28`.
The physical inputs, spec, and official GDS workflow match between the
two commits. The repo audit also passed on the tag commit itself.

```sh
git diff --exit-code cfcc3a00 v1.1.0 -- src macro info.yaml spec .github/workflows/gds.yaml
```

| Evidence | Where to check it |
| --- | --- |
| GDS, precheck, gate-level smoke tests, and viewer | [Run on the tag](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934) · [Main hardening run and artifacts](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189) |
| Maintained source, workflows, and qualification receipts | [Release-commit repository audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51488837956) · [Run the audit locally](../DEVELOPMENT.md) |
| Exact routed workloads and their scope | [Release notes](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) · [Protocol matrix](../guides/protocols.md) |
| FPGA evidence and hardware setup | [PYNQ-Z2 results and bitstream hash](../../fpga/pynq-z2/RESULTS.md) · [Board guide](../../fpga/pynq-z2/README.md) |
| Known limits and historical evidence | [Verification guide](../guides/verification.md) · [Report for v1.0](../reports/VERIFICATION_REPORT.md) |

### Replay the new firmware on the submitted netlist

Get the `tt_submission` artifact from the
[passing hardening run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189).
On Linux x86-64, set up the [project venv](../DEVELOPMENT.md#environment),
then run from the checkout. The script verifies the artifact files
before using the netlist and fetches the matching cell models and
Icarus package under `build/`.

```sh
gh run download 51475890189 --name tt_submission --dir build/v1.1.0-artifact
scripts/replay_release_gates.sh build/v1.1.0-artifact/tt_submission
```

The [artifact checksums](v1.1.0-artifacts.sha256) identify the original
GDS, OASIS, LEF, netlist, and nominal SPEF. The
[public OASIS file](https://kanishk234.github.io/protocol-emulator-asic/tinytapeout.oas)
matches the submitted OASIS byte for byte. The public GDS has different
creation and modification timestamps in the GDS records. The remaining
records match the original artifact.

This replay checks the four PDM and BiSS-C cases against the functional
gate model in 3 to 15 minutes, depending on the machine, after
downloads. The script verifies the test inventory and treats a skipped
case as a failure. The run uses no SDF delay annotation.
[Frozen firmware and test scope](../reports/FROZEN_RTL_CHALLENGE.md)
