# Phase 4 whole-chip lane and fabric toggle coverage

All **195 assigned directions** are accounted for at integration commit
`c9dfdd1b8011c29d4f09c9c1bbd5a5063e09c278`. Six whole-chip tests
observed 179 directions and source-bound proofs explain 16. The
[partner ledger](phase4_lane_fabric_partner.tsv) retains the full metadata for
each direction and links 44 aliases to their exact roots in the same instance
and direction. The [peer overlap ledger](phase4_lane_fabric_peer-overlap.tsv)
lists 63 observed directions from the peer's 379-direction assignment for
deduplication during integration. The
[receipt](phase4_lane_fabric_receipt.json) binds test sources, baseline sources,
XML, raw counters and proof outputs by SHA-256.

## Directed simulations

| Test | Independently checked effect | Assigned directions observed |
| --- | --- | ---: |
| `routine` | Both lanes complete CALLs under urgent reflex contention, read back the lane-specific K word through SRAM, and replace a sentinel with zero | 82 |
| `step` | In both lanes, host STEP holds fetched words and LD results in RIR for SPI readback, including `0xFFFF`, `0` and `0xA55A` | 66 |
| `guards` | Both lanes use RB and a reflex flag to progress, and the second lane output waits until the host consumes the first | 34 |
| `rx_producer` | U0 emits an ERR after a bad stuff bit and subsequently delivers a valid EVENT, changing the registered tag and its fabric copies | 14 |
| `fabric` | Each lane ingress forwards an accepted CTRL and DATA token or filters the CTRL and forwards the following DATA | 3 |
| `rx_lean` | U1 and U3 each replace a registered EVENT with DATA driven on the pads | 2 |

Per-test counts overlap. Every case passed on Icarus 12.0 and a fresh local
Verilator 5.049 devel build (`v5.048-343-g276f2f344`, mod). The project venv
provided cocotb 2.0.1. All six raw outputs reproduce the complete set of
46,622 archived toggle identities, including 45,964 project RTL identities
and the harness and macro identities. The archived executable reports
Verilator 5.053 devel. Reconciliation normalized each recording's source
root and resolved path components. Every other metadata field had to match
exactly. The original executable and raw archive were retained. All 207
bundle hashes and 220 baseline source hashes matched. The archive's hardware
source revision is `0a8192f5311020712ace45a5d1524e9c5378bfb9`.
The optional disposable-checkout replay reproduced the same 586 exact
pre-review directions. Three regenerated receipt hashes differ from their
archived counterparts: lane take constant, lane alias groups and pin alias
groups. The full gap list matched.

## Explained directions

- **12 lean receiver tag directions.** The compiled chip enables FULL on U0
  alone. With FULL=0, a lean pin unit drives its RX tag from ordinary RX or
  the disabled BITSYNC branch. Ordinary RX emits DATA (`00`) or EVENT
  (`10`), and the disabled branch supplies zero. Yosys proved
  `rx_tag[0]=0` for the elaborated lean pin unit with arbitrary state and
  inputs. A separate proof checked the producer register's reset base and
  one-step preservation for constant `tok_in[16]`. These results cover both
  directions of `tok_in[16]` and `tok[16]` in each of the U1, U2 and U3
  producers.
- **Four lane output diagnostics.** `load_full` stays zero after reset in
  L0 and L1. The two-state whole-chip proof keeps the compiled lane and fabric
  logic and abstracts unrelated datapath components with unconstrained outputs.
  A reset proof establishes both diagnostics and all consumer selector masks.
  A one-step induction checks that each port's decoded mask tracks its
  registered selection. From any state satisfying those mask invariants, the
  two-edge implication proves both diagnostics zero. Together these checks
  cover the first post-reset cycle and every later cycle. Starting from
  arbitrary inconsistent port masks can produce a counterexample in the
  abstraction, so the proved mask invariant is part of the proof. A scratch
  mutation bypassing the reflex output-availability guard fails the two-edge
  property and produces a witness.

The proofs ran with OSS CAD Suite Yosys 0.66+179 (`e74db6dea`). The
assignment contains no remaining open directions. The peer review owns the
merge and the final coverage decision. No checklist item was ticked.

## Reproduction

Use the project venv, the supplied coverage bundle extracted into a private
directory, and an OSS CAD Suite tool path. For each test run the following
from its own scratch directory with distinct `SIM_BUILD` and result paths.
The private evidence archive also contains the runner and the reconciliation
script.

```bash
source /path/to/project/.venv/bin/activate
tb="$checkout/test_internal/chip"
force="$bundle/build/linked-tx-chip-coverage/force-instance"
export PYTHONPATH="$tb:$checkout/tools"

make -f "$tb/Makefile" SIM=icarus SIM_BUILD="$out/icarus/sim" \
  TB_DIR="$tb" SRC_DIR="$tb/../../src" \
  MACRO_DIR="$checkout/macro/RM_IHPSG13_1P_512x16_c2_bm_bist" \
  COCOTB_TEST_MODULES="test_coverage_lane_$case" \
  COCOTB_RESULTS_FILE="$out/icarus/result.xml"

make -f "$tb/Makefile" SIM=verilator SIM_BUILD="$out/verilator/sim" \
  TB_DIR="$tb" SRC_DIR="$tb/../../src" \
  MACRO_DIR="$checkout/macro/RM_IHPSG13_1P_512x16_c2_bm_bist" \
  VERILATOR_BIN_DIR="$oss_cad/bin" VERILATOR_CPP="$force/verilator.cpp" \
  COCOTB_TEST_MODULES="test_coverage_lane_$case" \
  COCOTB_RESULTS_FILE="$out/verilator/result.xml" \
  'EXTRA_ARGS=--timing -Wno-fatal --coverage-toggle' \
  COCOTB_PLUSARGS="+verilator+coverage+file+$out/verilator/result.dat"
```

The private archive includes the two Yosys scripts, the selector-mask
instrumentation, the fault-control script and witness, and the solver logs.
Run the Yosys scripts from the checkout root with `yosys -s <script>`.
Replace the archived scratch prefix in the script inputs and fault witness
output if relocating the evidence directory. Run
`python reconcile.py "$checkout" "$bundle" "$results" "$output"`
to validate both XML results per case, the raw counter identities, and the
source hashes and to regenerate the ledgers.
