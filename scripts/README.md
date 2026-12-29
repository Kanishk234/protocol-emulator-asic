# Development and verification scripts

Run Python entry points from the repository root with `.venv` active. Add the
OSS CAD Suite to the end of PATH when a command needs Yosys, SymbiYosys or the
newer Verilator. [Development instructions](../docs/DEVELOPMENT.md).

## Routine development

| Entry point | Purpose |
|---|---|
| `setup_venv.sh` | Create/update the project Python environment |
| `check_all.sh` | Local lint, synthesis sanity and complete simulation checks |
| `gl_local.sh` | Test a supplied netlist, or synthesize a smoke-test netlist; select matching PDK models |
| `sigrok_smoke.py` | Check that independent waveform decoding works locally |
| `ci/repo_audit.py` | Check qualified inputs, official workflow bytes, generated files, links and vendor provenance |
| `ci/verify_integrated_candidate.py` | Validate the active physical-input manifest and its official/timing/replay receipts |

## Official artifact analysis

These tools inspect or simulate an existing successful official submission.
Use the official GDS workflow to harden a new design.

| Entry point | Purpose |
|---|---|
| `ci/protocol_replay.py` | Prepare and validate the 22-case routed protocol suite |
| `ci/phase3_replay.py` | Prepare and validate five showcase groups, totaling 28 cases |
| `ci/official_timing_audit.py` | Read-only STA on the actual routed database and extracted parasitics |
| `check_routed_xprop.py` | Selected reset/startup checks on the routed netlist |

The corresponding manual workflows bind the source commit, successful official
run, netlist and PDK. Use those workflows rather than copying a recipe from an
old experiment report. The [evidence index](../docs/reports/README.md) points to
the accepted results.

## Formal verification

`formal_*.py` scripts instrument copies of native RTL and run named properties,
reachability checks and deliberate fault controls. They write raw output under
`build/`. Our separate formal workflow lists the maintained suite.

- `formal_channels.py`, `formal_pin_rx.py` and `formal_pin_unit.py` cover
  channel/RX and scoped pin-unit properties.
- `formal_scheduler.py`, `formal_sram_rotation.py` and `formal_decode.py`
  check arbitration, SRAM slot routing and instruction fields.
- `formal_host_slots.py`, `formal_host_write_guards.py` and
  `formal_lane_host_guard.py` check the host-write policy at their stated
  boundaries.
- `formal_tx_arithmetic.py` and `formal_tx_cursor.py` check TX arithmetic,
  command scheduling and composed effects.
- `formal_status_queue.py`, `formal_status_candidate_integration.py` and
  `formal_merged_pin_output.py` retain status-queue fault reproduction and
  current production integration/output checks. The first two are about the
  queue of v1.1.0. `formal_bs_queue.py` proves the one of D-216.

`six_faults.py` plants [six chosen faults](../docs/reports/SIX_FAULTS.md) in the blocks of two of these proofs, which must
catch them.

The `formal/` directory supplies SBY tasks and property harnesses. A task named
as a mutation or baseline control may be expected to find a counterexample;
that is different from a native property failing. Consult
[the accepted property scopes](../docs/CLAIMS.md#phase-3-formal-gate-audit), not
just a script's exit status. These are not whole-chip proofs.

## RTL and model comparison

`ci/phase4_lockstep.py` runs source-bound seeded RTL/model shards and validates the complete 100-million-clock aggregate. The separate manual `phase4-lockstep` workflow runs twenty five-million-clock shards with at most four jobs active. Run a smoke shard to check your environment before starting the full campaign. The [accepted lockstep receipt](../docs/reports/phase4_lockstep_100m.json) records the source, seeds and covered clocks.

## FPGA and extended campaigns

`check_basys3_synthesis.py`, `build_basys3.py` and `check_fpga_sram.sh` support
the maintained Basys 3 path. Vivado runs on Windows through WSL interop; the
build script handles the boundary. No board programming or measured hardware
result is implied by building a bitstream.

`fuzz_tripc_schedules.py` and `fuzz_tripc_pipeline.py` run the declared compiler
campaigns. Their seeds, supported schedules and exclusions matter to the claim.

## Retained diagnostics

The status-merge screen uses the [candidate patches](fixtures/status-merge/).
The screen, `check_status_merge_candidate.py`,
`check_status_candidate_chip.sh`, `replay_pin_unit_status.py`,
`formal_pin_se0.py`, and current-engine PDN helpers preserve investigations
that led to the qualified core. A passing historical screen is not fresh
official qualification. Old staging tests use a pinned source checkout.

See the [archive guide](../docs/archive/README.md) for the original experiment revisions.
