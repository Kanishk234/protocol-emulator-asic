# TRIPWIRE handoff — December 5, 2026

Phase 4 is in progress: **3/9 exit items are complete**. Start with this file,
the latest WORKLOG entry and `docs/design/phases/PHASE4_STRETCH_AND_FREEZE.md`.

## Hardware baseline

Official main GDS run **47246278170** qualifies the real design: 8×4 CMOS5L,
two lanes, four pin units, 512×16 SRAM, 20 ns clock. Reported functional slow
setup reserve is +0.359268 ns; fast hold is +0.146526905867 ns under the documented
SRAM signoff policy. RTL, physical configuration, macros, info.yaml and official
workflows are unchanged by this session. Firmware fixes do not reopen Phase 2.

Revision `f031210edb3da095bfdba93500d89d5f16f11865` has all seven push
workflows green, including unit 47558360630, formal 47558360658 and functional
matrix 47558360670. The earlier nightly 47541352963 passes at `7defd5d` on
unchanged campaign inputs. The new repeated-SPI proof and its separate formal
workflow addition need fresh CI after publication. Check remote state:

```sh
gh run list --branch main --limit 15
```

An [earlier complete push run list](reports/phase4_checkpoint_71a7200.json)
records the exact commit, seven successful conclusions and workflow links.

## What changed

- Repeated default SPI bytes now have a native lane/RX/TX/selection/owner proof,
  rather than just fixed one/two-byte delivery. Payloads, pauses and complete-byte
  CS release/reselection are arbitrary within the declared timing and host-drain
  premises. The [report](reports/PHASE4_SPI_TRANSACTIONS.md) and source-bound
  [receipt](reports/phase4_spi_transactions.json) distinguish this from partial-byte
  abort/recovery. A one-clock CS abort can overrun the event path and is retained
  as a real BMC counterexample. No hardware fix or general abort promise is made.
- I2C write-side arbitration firmware now waits for observed SCL rise after
  stretching, preserves STOP-to-START bus-free time, and waits for a scheduled
  SDA START edge before starting the SCL timer. It uses one lane, 12 slots,
  two units and 153 SRAM words. It is write-only, with one outstanding byte;
  reads, repeated START and arbitrary multi-controller clock synchronization
  remain outside its scope. The existing full controller is retained.
- The existing controller default is PERIOD=130, giving a 65-clock low phase
  suitable for Fast-mode. Explicit 124-clock cases remain functional stress
  settings; they are not Fast-mode timing-compliance evidence.
- New tests check normal writes, NACK, long/short stretching and back-to-back
  host STOP/START writes. A separate edge oracle checks sampled UM10204 low,
  high, cycle, data setup, START hold, STOP setup and bus-free limits. It checks
  Standard/Fast recipes at PERIOD=500/130; analog timing is outside the tests.
- Two-byte native SPI composition now passes with proved input-timer refinement,
  completion covers and fault controls. The native memory-lane CTRL-only lemma
  supports an I2C full-fabric/guard first-ACK proof with arbitrary event gaps
  >=40 clocks. The reduced proof uses L1's proved boundary behavior; the full
  hardware remains in RTL, synthesis and GDS.
- Conservative first-ACK delivery needs command availability by clock nine,
  rather than the old transmitter lemma's eight. A new native proof covers
  nine with the original setup/hold gates. The premise audit preserves the
  remaining native wire-RX and later-memory obligations.
- Native sampled-pad RX now has an unbounded receive-side proof with the current
  top-level unit parameters: three-clock observer publication, correct DATA and
  EVENT polarity, and 8/1 framing. Two complete transfer covers and three actual
  fault counterexamples pass. Selection, drain and TX interaction remain premises;
  see [the scoped report](reports/PHASE4_I2C_WIRE_RX.md).
- Native ACK TX/RX composition now passes unbounded induction with open-drain
  SDA feedback, correct byte framing and self-echo suppression. Each response
  command may arrive independently within 3–9 clocks. Both complete-transfer
  covers and both fault controls pass. [Scope](reports/PHASE4_I2C_ACK_RX.md).
  Read-only state exports exist only in proof copies; removing them restores
  the native functional text exactly. All helper invariants are asserted.
- Directed host checks pass on both simulators and exercise 255 previously-zero
  native direction points. The original 694 zeros remain recorded; 439 are
  still zero in both runs. This is component coverage, not whole-chip closure.
- The later two-test host suite adds owner, IRQ, token, lane-strobe and address
  boundary transactions. It passes 2/2 on both simulators. Its exact review now
  accounts for all 694 original host zero counters: 422 are observed and 272
  retain checked explanations. The pad-owner component's 17 baseline zeros are
  likewise accounted for. [Current component review](reports/PHASE4_COMPONENT_COVERAGE_REVIEW.md).

## Verified locally

- Final firmware models: **36/36**, including deliberate fault controls.
- Final expanded I2C matrix: **35/35 under both Verilator and Icarus, and
  35/35 on the exact qualified official netlist**, with zero failures/skips.
  There are 32 functional cases and three completeness checks. The gate replay
  completed in 1,640.99 seconds; exact inputs were rechecked after completion.
- CI-helper/model validation: **280 tests pass**; assembler/compiler regression:
  **36 pass**. Host boundary test: **1/1 on Icarus and Verilator**.
- New SPI burst, I2C prefix and nine-clock ACK proofs: native safety and covers
  pass; every deliberate fault has an actual counterexample. Accepted scope is
  in `docs/reports/PHASE4_PROTOCOL_COMPOSITION.md` and the linked receipts.
- Repeated SPI safety is unbounded ABC PDR; two completion covers and all four
  fault/premise controls have their expected outcomes. Reproduce with
  `source .venv/bin/activate`, append `~/oss-cad-suite/bin` to PATH, then run
  `python scripts/formal_spi_transactions.py`. The workflow uploads generated
  images, raw logs and traces under `formal-phase4`; these outputs are ignored
  locally and are not needed in Git to regenerate the result.

## Completed local tests and retained outputs

No local test or monitor remains running at this checkpoint. Final gate replay
is in `build/phase4-i2c-final-qualified-gl`: `run.log`, `results.xml`, all three
loss/normal/standard JSON collectors and the matching preflight/recheck receipts.
The [accepted progress receipt](reports/phase4_i2c_arbitration_progress.json)
records current source bindings, all 32 functional case identities, XML/log and
collector hashes, and the exact netlist/four-model qualification. This is a
functional netlist simulation without SDF; it does not replace physical signoff.

Native output directories are `build/phase4-i2c-final-icarus` and
`build/phase4-i2c-final-verilator`. Older 17/30-case passes do not qualify the
final firmware; the a7a58a9 loss-only receipt is retained as history.

New host outputs are `build/phase4-host-directed-{icarus,verilator}.xml` and
`.log`, their extremes/transactions JSON collectors and
`build/phase4-host-directed/coverage.dat`. The component reviewer needs retained
historical `build/phase4-coverage/{combined-report.json,host.dat,pins.dat}` plus
`build/phase4-pins-reset/coverage.dat`. These raw baselines are local, not in Git;
do not assume they are available as GitHub artifacts. The report documents
source-root options for retained raw data from a different workspace.

Build outputs are ignored and local to this workstation. Another clone must
reproduce runs or download corresponding CI/official artifacts. Raw logs,
waveforms and build trees are intentionally absent from Git.

## Reproduce and continue

Always use the project venv. Append the CAD Suite to PATH so system Icarus stays
first for native RTL. Offline sigrok needs the normal local environment: the
sandbox previously returned empty decoder output after libusb initialization
failed. Empty/missing decoding must remain a test failure.

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_spi_program.py
python scripts/formal_spi_program.py --words 2
python scripts/formal_i2c_prefix_composition.py
python scripts/formal_i2c_ack_command_window.py
python scripts/formal_i2c_wire_rx.py
python scripts/formal_i2c_ack_rx.py
python scripts/ci/phase4_compiler_premises.py
python scripts/ci/phase4_component_coverage_review.py
python scripts/ci/phase4_lean_constant_review.py
python scripts/ci/repo_audit.py
```

Our separate `phase4-functional` workflow contains exact native matrix commands,
result variables and model tests. It runs the new I2C and host tests on both
simulators. Our separate `formal` workflow reproduces the proof chain above.
The 100-million-clock campaign does not need repeating for unchanged RTL.

For gate replay, use `scripts/ci/phase4_gate_inputs.py` before simulation.
The local final netlist is
`build/main-gds-47246278170/runs/wokwi/final/nl/tt_um_tripwire.nl.v`, SHA256
`84c8f0085091ffebe18b83969f9fd4520014740488f62a643ac0d240f5dded1b`.
The matching local PDK is `build/phase4-qualified-pdk`; its recorded revision is
`e73adb4045731ddec21634146d536380057f6a26`. Use Icarus 13 for GL, including
its `-B` library directory and UDP file. The current native/gl commands and
all four expected model hashes are in the preflight helper and receipts.

## Remaining work, in order

1. Check fresh CI for this documentation checkpoint. Final qualified GL is
   accepted; do not repeat it unless its bound inputs change. Continue the
   remaining composition work below on the unchanged hardware.
2. Finish SPI/I2C L5b composition. The receive-only wire RX/framing lemma now
   passes; ACK TX/RX interaction is also proved with supplied commands. Connect
   guard selection, actual producer drain and lane/fabric command delivery to
   these lemmas; then cover read-data transmission, queued responses, later memory
   reads/writes and recovery. Repeated SPI now proves complete-byte CS changes
   under explicit interbyte gaps and host readiness; partial-byte abort service
   and faster host/interbyte schedules remain outside that theorem. New UART 8E1 remains
   outside the accepted default 8N1 theorem.
3. Finish functional/toggle review. Host and pad-owner recorded zero-counter
   review is complete within those component scopes. Chip, full/lean pin-unit
   and lane review remain open, along with the wider protocol matrix audit.
   The line target is already 99.70%. Do not infer per-instance coverage from
   wildcard groups or transfer these component hits into chip counts.
   The bounded lean review now explains 596 of 1,395 zeros from explicit masks,
   cached flags and no-BITSYNC assignments; 799 remain unresolved. Its retained
   raw input is `build/phase4-coverage/pin-lean.dat`; see the source-root option
   and scope in [the report](reports/PHASE4_LEAN_CONSTANT_REVIEW.md). No long
   local campaign or automatic launcher is running.
4. Once verification closes, choose the freeze commit; require all listed CI,
   unchanged official GDS jobs and Basys 3 on that revision. Record area/job time,
   then publish freeze-rtl, matching release assets and viewer. These gates
   remain unchecked. Do not start Phase 5 or change official workflow jobs.

No monitor/automatic workflow-launch daemon was created. Ignored scratch proof
experiments are research history; maintained scripts and committed receipts are
the handoff. No completed Phase 4 or silicon-testing claim is made.
