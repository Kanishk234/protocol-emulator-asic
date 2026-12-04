# Physical design and CI

This document describes the qualified flow and maintained build entry points.
The [baseline](../BASELINE.md) records exact inputs and measurements; the
[evidence index](../reports/README.md) separates those results from experiments.

## 1. Platform facts

| Item | Qualified design |
|---|---|
| Process and template | IHP CMOS5L; Tiny Tapeout IHP Verilog template main |
| Allocation | 8×4 tiles |
| Internal clock | 20 ns / 50 MHz |
| Core | Two lanes, four pin units, one 512×16 SRAM; U0 has the full feature set |
| Official action | `TinyTapeout/tt-gds-action@ttihp27a`, `pdk: ihp-sg13cmos5l` |
| Accepted main run | 47246278170: GDS, precheck, gl_test and viewer pass |
| Build runtime | GDS job 2h48m41s; detailed routing 1h22m15s |

The accepted run used LibreLane 3.1.0.dev8 and PDK revision
`e73adb4045731ddec21634146d536380057f6a26`. Receipts also bind the action and
support-tool commits. The workflow references can move upstream; inspect each
run's resolved versions rather than assuming the same YAML means the same tools.

Internal timing closure does not characterize external pads, board wiring or
analog bus behavior. No measured TRIPWIRE silicon or board result is claimed.

## 2. Physical configuration

The project configuration in `src/config.json` is frozen by D-184, D-185 and
D-196. Its clock, pins, latches, macro views, repair settings and flow-step
substitutions are part of the qualified recipe. The original three-field
whitelist is historical, not the present rule.

A physical/configuration change needs a recorded decision and fresh
qualification. Preserve every acceptance gate. The current-input audit checks
exact file hashes and permits only the reviewed SRAM signoff policy and derived
abstract selection; changing a density, margin or clock is not a cleanup.

D-185 disables unsupported SRAM Magic DRC and abstract-overlap fatality while
requiring full-GDS CMOS5L KLayout DRC to pass. The current run reports zero raw
Magic overlaps, but full Magic DRC was not run. LVS, setup/hold, electrical,
antenna, power-grid and routing checks remain required. Ordinary all-endpoint
setup worst slack is 0 ns because of latch endpoints; the separate read-only
extracted audit measures positive functional setup reserve.

## 3. SRAM integration

The macro is `RM_IHPSG13_1P_512x16_c2_bm_bist`, instantiated at
`u_chip.u_sram.sram`. Its licensed GDS, LEF, timing corners, CDL and behavioral
models remain in `macro/`; provenance records the source and hashes. The
port-only `src/` view is for synthesis, not simulation.

The qualified config selects `src/sram_pdn.lef`, derived from the vendor LEF.
D-196 changes only four obstruction apertures where actual macro GDS geometry
has been checked for clearance. Vendor GDS and power-pin geometry are preserved.
This is not permission to move LEF pins or erase real obstructions. The
`scripts/ci/sram_pdn_abstract.py` helper generates/checks the abstract against its
reviewed geometry; its tests reject incompatible edits.

`src/pdn_cfg.tcl` and `PDN_MACRO_CONNECTIONS` implement the reviewed Metal4
power connections for VDD!, VDDARRAY! and VSS!. Official power-grid/LVS checks
are required evidence; a successful LEF edit alone does not establish that the
macro is powered.

## 4. Latch arrays

Intentional ASIC latches are confined to `trw_slots.v` and `trw_pin_cfg.v`
under D-038 and the later qualified configuration. Their clock-gated write
paths are part of timing analysis. Slot writes require the target lane halted;
shared pin configuration requires all lanes halted under D-193. Do not alter
these structures or suppress their timing checks during cleanup.

The FPGA build uses explicit storage substitutions. An FPGA result is not proof
that ASIC latch timing or macro integration is correct.

## 5. Routing and runtime

A GitHub-hosted job has a six-hour limit. The GDS job is the critical one;
precheck, gate-level tests and viewer run as separate jobs, so total workflow
time can be longer. The project's detailed-routing target is under four hours.

Record global-routing overflow, extracted timing, final violations and actual
routing runtime when comparing hardware changes. Cell count or placement-stage
slack alone is insufficient. Make one hardware change per hardening so a result
can be attributed to its inputs. Preserve the last qualified source as fallback.

The current design has zero required final violations, +0.359268 ns slow
functional setup reserve and +0.146527 ns fast hold. These measurements belong
to the recorded source, configuration and tools, not arbitrary later changes.

## 6. Workflows

| Workflow | Role |
|---|---|
| `test` | Official top-port RTL smoke tests on pushes |
| `gds` | Official hardening, precheck, top-port GL tests and Pages viewer |
| `docs` | Official datasheet build from `info.yaml` and `docs/info.md` |
| `fpga` | Unchanged manual iCE40 build; informational, not the Basys 3 gate |
| `lint`, `unit`, `repo-audit`, `formal` | Project push/manual checks: lint, model/RTL regression, repository qualification and scoped proofs |
| `nightly` | Complete Python suite including slow tests, plus the alternate lane firing-period campaign |
| `protocol-replay` | Manual 22-case functional replay of a successful official submission |
| `phase3-netlist-replay` | Manual 28-case showcase replay in five groups |
| `official-timing-audit` | Manual read-only functional setup audit of official extracted inputs |
| `status-merge-screen`, `current-engine-pdn` | Retained manual diagnostics; not current qualification gates |

Official workflow job definitions are unchanged. Only the GDS trigger block is
ours: hardware paths and concurrency control when hardening starts. Add other
automation as separate workflows.

A hardware-path push can cancel running hardening. Before publishing during a
run, inspect `git log origin/main..main -- src info.yaml macro`. Documentation,
tools and test changes do not trigger GDS under the current filter. They still
trigger ordinary CI.

Keep `info.yaml` source files and `test/Makefile` sources synchronized. Pages
uses GitHub Actions deployment through the official viewer job. A green older
run is not evidence for changed physical inputs; compare run/source/artifact
identities explicitly.

## 7. Gate-level tests

`test/` uses only top-level ports, allowing the same tests to run against RTL
and the official netlist. White-box tests belong in `test_internal/`. The
three official GL smoke tests and the larger manual replay suites have distinct
scope. Required sigrok decoding is supplied by the replay workflows, not the
unchanged official smoke job.

Use explicit reset and firmware/data loading; SRAM is not assumed to start at
zero. Tiny Tapeout Icarus 13 and matching cell models are required for our
qualified GL path. [Development instructions](../DEVELOPMENT.md) explain the
local helper and PDK override. These are functional simulations without SDF;
extracted STA supplies timing evidence.

## 8. FPGA build

The maintained full-design build targets Basys 3 / Artix-7 at 50 MHz. Files are
in `fpga/basys3/`; `scripts/check_basys3_synthesis.py` checks mapping and
`scripts/build_basys3.py` drives the Vivado build, including Windows/WSL path
handling. Board storage substitutions replace the ASIC-specific structures.

[The qualified receipt](../reports/phase3_final_basys3_result.json) records
+3.157 ns setup, +0.037 ns hold and zero routing/DRC findings. This covers the
internal clock and stated FPGA substitutions, not external Pmod timing or
physical board operation. No board has been tested. The template's iCE40
workflow is separate and informational.

## 9. Freeze procedure (Phase 4)

1. Finish the Phase 4 verification requirements and choose the freeze commit.
2. Run the official GDS workflow manually on that exact commit. Require all
   four jobs, the routing/runtime limits, the other required CI and the Basys 3
   build specified by the phase checklist.
3. Record the final area, corner timing, overflow, violations and runtimes in
   `docs/reports/AREA.md`, with source and artifact identities.
4. Tag `freeze-rtl` and archive the accepted GDS artifacts as release assets.
5. Further RTL fixes require a logged bug and fresh physical qualification.
   Firmware, tests, tools and documentation may continue under their own checks.

This remains the existing freeze requirement. The repository cleanup does not
waive or complete it.

## 10. Measurement records

Use [AREA.md](../reports/AREA.md) for the historical measurement ledger and
[BASELINE.md](../BASELINE.md) for the accepted current result. Include source,
config/tool identities, area/utilization, corner timing, global-route overflow,
final violation counts, detailed-routing time, GDS job time and downstream job
results. Preserve raw output as artifacts and commit compact receipts with
clear scope. Screens, model-only estimates and failed candidates remain
historical evidence rather than replacement signoff.
