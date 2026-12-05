# TRIPWIRE handoff — December 4, 2026

Phase 4 is in progress: **3/9 exit items are complete**. Start with this file,
the latest WORKLOG entry and `docs/design/phases/PHASE4_STRETCH_AND_FREEZE.md`.

## Hardware baseline

Official main GDS run **47246278170** qualifies the real design: 8×4 CMOS5L,
two lanes, four pin units, 512×16 SRAM, 20 ns clock. Reported functional slow
setup reserve is +0.359268 ns; fast hold is +0.146526905867 ns under the documented
SRAM signoff policy. RTL, physical configuration, macros, info.yaml and official
workflows are unchanged by this session. Firmware fixes do not reopen Phase 2.

The previous published revision `a7a58a9` has all seven push workflows green.
The commits containing this handoff need their own CI results. Check current
remote state rather than assuming that older green runs qualify a later revision:

```sh
gh run list --branch main --limit 15
```

## What changed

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
- Directed host checks pass on both simulators and exercise 255 previously-zero
  native direction points. The original 694 zeros remain recorded; 439 are
  still zero in both runs. This is component coverage, not whole-chip closure.

## Verified locally

- Final firmware models: **36/36**, including deliberate fault controls.
- Final expanded I2C matrix: **35/35 under both Verilator and Icarus**, with
  zero failures/skips. There are 32 functional cases and three completeness checks.
- CI-helper/model validation: **241 tests pass**; assembler/compiler regression:
  **36 pass**. Host boundary test: **1/1 on Icarus and Verilator**.
- New SPI burst, I2C prefix and nine-clock ACK proofs: native safety and covers
  pass; every deliberate fault has an actual counterexample. Accepted scope is
  in `docs/reports/PHASE4_PROTOCOL_COMPOSITION.md` and the linked receipts.

## Running local tests

These processes run in this WSL workspace, separately from GitHub Actions:

| Run | Log | Expected final count |
|---|---|---:|
| Final qualified-netlist I2C matrix | `build/phase4-i2c-final-qualified-gl/run.log` | 35/35 |

Results XML and loss/normal/standard JSON receipts are beside each log. Accept
only complete XML with zero failures/errors/skips, matching source hashes and
all three JSON collectors. The qualified replay also requires the preflight
receipt and exact netlist/four-model hashes. Update the progress report once
those checks pass. **Older 17/30-case passes do not qualify the final firmware.**
The a7a58a9 loss-only qualification is preserved as a historical receipt.

Build outputs are ignored and local to this workstation. Another clone must
reproduce runs or download the corresponding CI/official artifacts.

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
python scripts/ci/phase4_compiler_premises.py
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

1. Collect final qualified GL and fresh CI results; investigate actual failures
   before editing anything. Complete source-bound acceptance receipts.
2. Finish SPI/I2C L5b composition. Native wire RX/framing and its three-clock
   publication premise, U0 selection/queued-response composition, later memory
   reads/writes and recovery remain open. Two-byte continuously-selected SPI
   does not prove arbitrary transactions or CS changes. New UART 8E1 remains
   outside the accepted default 8N1 theorem.
3. Finish functional/toggle review. The line target is already 99.70% on the
   unchanged RTL; remaining zero-toggle points still need honest classification
   or directed exercise. Do not infer per-instance coverage from wildcard groups.
4. Once verification closes, choose the freeze commit; require all listed CI,
   unchanged official GDS jobs and Basys 3 on that revision. Record area/job time,
   then publish freeze-rtl, matching release assets and viewer. These gates
   remain unchecked. Do not start Phase 5 or change official workflow jobs.

No monitor/automatic workflow-launch daemon was created. Ignored scratch proof
experiments are research history; maintained scripts and committed receipts are
the handoff. No completed Phase 4 or silicon-testing claim is made.
