# Phase4 proof-gate work map — December 16

Phase4 remains3/9. L5b is the only OPEN exit gate dedicated to program proofs.
F-SCHED-3/F-ISO-1 is a separate formal exit gate already checked off. Formal
CI must also pass on the selected freeze revision; that is a final same-source
acceptance requirement, not another new whole-chip theorem.

## What L5b actually requires

The [phase checklist](../design/phases/PHASE4_STRETCH_AND_FREEZE.md) and
[verification contract](../design/VERIFICATION.md) require properties for the
compiled shipped I2C target, default UART RX and SPI target, reconciled with
tripc reports. This is conditional digital verification under documented legal
peer/configuration/reset/drain premises, not universal protocol conformance,
analog timing or a theorem about every possible program.

| Work package | Present evidence | Still required before accepting L5b |
|---|---|---|
| UART RX: no OVERRUN at configured default baud with contiguous frames | Conditional default115200 8N1 acceptance combines native unbounded lemmas and a256-frame decoded full-chip witness | Qualified-source audit49044166729 passes exact source/image/native solver record and compiler-premise review; retain that binding and host-drain/receive-only premises at freeze. The separate8E1 image is outside this theorem. |
| SPI target: owning MISO pad carries the correct bit at the sample edge | Conditional unbounded repeated-complete-byte proof with native RX traffic, compiled lane, native TX and owner mux; covers and four actual controls | Qualified-source audit49044166729 passes source/image/compiler/solver review. Preserve mode0/eight-bit/rise sampling, drained HOST_OUT, publication/setup and phase/tail/interbyte constraints; partial-byte abort/zero-gap/max-rate behavior is not implied. |
| I2C cold native integration | Fresh qualified-source runs49152664604 and49152676952 are independently accepted. The first proves actual L1/SRAM/full wire-fabric-owner path through ACK/NACK consumption; the second proves the next cached FF through L0/fabric to native TX command `70FF`. Both have unbounded induction, decoded covers, reset diagnostics, exact regenerated graphs and two actual controls. | The controller proof ends before a second wire byte/STOP; next-command ends at TX admission before transmission. Neither covers warm/repeated/write/recovery or alone completes L5b. Retain exact source and endpoint scope. |
| I2C generic cold write | All65536 pointer/data pairs pass exact650-frame fixed-schedule BMC with actual completion by640 in49071933979, independently accepted in990s | Not unbounded/warm/full-profile/general later-state acceptance. Original ABC fault search ends ERROR/no VCD; recovery49074081458 and duplicate recovery49147318988 independently verify the original witness constraints and replay an actual native FAIL/VCD. The latest receipt confirms corrupted store at clock425, pointer0/address32, expected0/actual1. Original status remains ERROR. |
| I2C complete current read/write cases | Qualified-source run49151975576 now has independently accepted finite cold read/STOP evidence: decoded START/A1/two`FF` bytes/ACK/NACK/STOP/drained idle, fourteen real SRAM returns, 450-clock BMC and four actual controls. Its strengthened unbounded induction TIMEOUT at1800s on step0, with no PASS/FAIL. Fresh ABC PDR read/write jobs49151975581 also TIMEOUT at2400s without a returned counterexample. | Full read/write history49151975600 hit the 7200s limit in both jobs. The write base case passed. Both induction checks were still running at timeout. See the artifact review and proposed composition boundary below. Bounded fixed cases and timeouts do not establish arbitrary transactions/profiles or whole L5b. |
| I2C broader native delivery/memory paths | Finite protocol matrix and individual native components exist. The warm pointer/repeated-START/stored-data harness passes27 native cases plus eight command-window and eight minimum-high cases. All65536 pointer/data pairs now pass independent1500-frame ABC BMC for the fixed internal8/8-clock schedule, with completion by1490; strict source/config/compiler/snapshot review is recorded in phase4_warm_abc_bounded_accept_49141224975.json after11001.403s. This is bounded evidence only. The original warm wrong-readback task ended ERROR in witness conversion; corrected replay49148399984 failed at hosted-runner shutdown/exit143 while checking frame1081, with no actual native FAIL/VCD. Separate cold wrong-store recovery49147318988 is independently reviewed and accepted; see phase4_abc_recovery_accept_49147318988.json. | Compose required ACK/SDA behavior through general read/write payloads and pointers, queued responses, later SRAM work, warm/repeated transactions and documented recovery. Use actual compiled lanes, fabric/producer release, guard and pins; matching separate latency numbers alone is insufficient. Recover and independently accept an actual warm fault VCD. The positive BMC does not establish unbounded induction, named400kHz/1MHz full timing, arbitrary pauses/queues/recovery, or full L5b/compiler composition. |
| I2C400k/1M ACK/SDA timing | Native ACK setup/hold and command-window lemmas pass within declared profiles | Establish their premises from actual full-program command availability for the accepted transaction classes, including intended START/STOP changes while SCL is high. Do not replace real delivery with supplied replies/takes. |
| Compiler/report reconciliation | Maintained premise audit deliberately has native_wire_rx_composed=False and later_transaction_memory_composed=False | Check the actual slot/register/constants/ROM image, service/guard bounds, profiles and assumptions against tripc reports. Resolve mismatches as bugs. Flip neither flag without the missing accepted composition. |
| Final source-bound acceptance | Independent acceptance tools check snapshots/logs/status/decoders/negative controls for existing scoped results | Bind all claimed theorems to the chosen hardware and compiled program inputs; review actual engine PASS, nonvacuous covers, required actual FAIL/VCD controls and explicit premises. Fresh conditional-prefix chain49044166729 is independently accepted on qualified BS source; refresh any subsequently affected chain. No historical hash substitution or timeout/error acceptance. |

### Full transaction-history timeout review

The native graph, configuration and compiled snapshots were regenerated and
matched against the artifacts from [49151975600](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49151975600).
Read reached base frame 57 and attempted induction at step 17.
Write passed the depth-64 base case and attempted induction at step 15.
The [read receipt](phase4_i2c_history_read_timeout_49151975600.json) and
[write receipt](phase4_i2c_history_write_timeout_49151975600.json) record the
controlled timeouts.

The [cold admission review](phase4_i2c_admission_49174635414.json) rebuilt
the symbolic proof, fixed cover and 260-clock diagnostic from run 49174635414.
The 32-step k-induction passed for the native TX, framing, owner and SRAM
conditions at the second command. Slot 1 issues the entry read, slot 2
returns 299 and slots 3 and 0 point at RPC 299. The witness reached cover
at step 214. L1 took ACK at observer clock 198, L0 took the reply at 200
and TX took 70FF at 202. [Run 49175969079](phase4_dec16_checks.json) matched the native source
hash and produced FAIL with a VCD at each deliberately wrong expectation,
TX at line 1349 and SRAM entry at line 1343. These controls change expected
values only.

[Single-pause replay](phase4_i2c_pause_replay.json) reached second NACK,
STOP delivery and drained idle with 14 SRAM requests in 336 Icarus cases.
Each case stretched one of phases 0 through 20 by 1, 2, 3 or 16 clocks,
for each of four initial rotations. The read address was A1 and both bytes
were FF. The harness truncates boot minus four to three host-select bits.
Both register writes are enabled only for boot 4 through 7, where the
selection fits. No RTL change was needed.

Next prove the suffix with arbitrary pauses through NACK and STOP. Check
every state dependency against the admission guarantees before using it.
The reset simulations do not establish arbitrary-pause induction.

### BITSYNC status-event coverage probe (candidate only)

The native arbitrary-static-configuration attempt49140793157 found a real
step7 overlap of `st_second` and `st_clash` during readback while an external
sync event competes. Therefore the proposed two-source exclusion is false in
that harness and supplies no coverage explanation. It does not by itself show
a chip bug or map any original zero counter. The narrower native property
`!st_third` passed and was independently accepted in49144281243. Exact mapping
explains two full-pin and two U0-chip zero directions, with no new hits; the
counterexample is retained. Neither result closes whole-instance coverage.

The current read induction scope smoke now passes in cloud on distribution
Icarus. Its witness/450-clock BMC pass; induction fails on observer read-count
provenance, with a saved state RPC304/read-count0. The older declaration-order
frontend failure is resolved. Complete-graph PDR is an independent reachability
attempt on unchanged source/premises, not a new assumption or accepted result.

Evidence details: [UART](PHASE4_UART_ACCEPTANCE.md),
[SPI](PHASE4_SPI_TRANSACTIONS.md), [native I2C](PHASE4_I2C_NATIVE_CONTROLLER.md),
[read](PHASE4_I2C_READ_TRANSACTION.md), [write](PHASE4_I2C_WRITE_TRANSACTION.md),
[PDR research](PHASE4_I2C_PDR_RESEARCH.md),
[compiler-premise audit](phase4_compiler_premise_audit.json).

## What remains outside that proof exit gate

| Other exit item | Status / completion requirement |
|---|---|
| Functional coverage and matrix | OPEN. Line coverage987/990 exceeds95%, but chip toggle review and listed rate/error cells remain. BITSYNC49066381695 adds72 exact exercised full-pin directions; native retained-state proof49071933968 and status PDR49144281243 explain scoped full-pin/U0 chip directions. The carrier bound is now cloud-accepted in49147319059 and explains two more full-pin `ct[24]` directions (17->15), with no new hits or transfer to lean/chip counters. Status queue49173594214 adds six full-pin hits (15 to 9). 1MHz arbitration and SPI target maximum-rate reconciliation remain open. Source explanations are not hits. The available raw combined lean baseline predates five changed sources and is correctly rejected by the strict reviewer. Workflow49148399734 was canceled and produced no artifacts. The first eight jobs of49163258475 have reviewed component and rotation evidence. The remaining matrix jobs and chip zero-counter work are open. |
| Select freeze revision with CI and required FPGA build | OPEN. All required workflows, including formal, must pass on one revision and the build/timing result required by the then-approved FPGA target must match it. Current checklist/D-022 still say Basys3; user reports likely PYNQ-Z2 availability and asked to defer FPGA work until proof/coverage advance. Resolve the target through a DECISIONS proposal before changing requirements or claiming the gate. No physical-board demonstration is required for this gate. |
| Official freeze GDS and AREA | OPEN. Existing combined-fix hardware is qualified; final official GDS on the selected freeze revision must finish within six hours and have the final AREA row. Physical signoff checks are distinct from program proofs. |
| freeze-rtl tag and matching release artifacts | OPEN, after the preceding evidence is accepted. |
| Frozen Pages/viewer | OPEN. Confirm the displayed design is the frozen revision. |

The other three checklist items are already checked: approved CAN deferral,
100M compared clocks, and reaction/isolation properties. Optional Hardcaml is
approved-deferred and does not reappear as a prerequisite. Phase5 work starts
only after every Phase4 exit item actually passes.

Working dependency order: finish/accept program proofs AND coverage/matrix;
select one revision; pass its required CI/Basys3 and official freeze physical
flow; publish matching tag/artifacts; verify Pages/viewer. A newly discovered
real hardware bug would require a reviewed fix and affected requalification;
a verification/documentation-only change does not by itself require new RTL.
