# Fresh conditional I2C prefix CI

Older formal CI jobs reject a changed BS source before starting a solver.
This rejection is correct for transferring their historical accepted receipt.
The new runner makes a fresh proof attempt on current qualified hardware;
it does not relabel that old receipt or remove a functional assertion.

## Source and theorem boundaries

The historical parent supplies only its generator/source inventory. The native
context check permits exactly the already qualified trw_pin_bs.v delta, checks
the physical qualification and unchanged EVENT-projection inputs, and rejects
all other inherited changes. Current transitive inputs, workflow, compiled
image, native snapshots and solver task configuration are recorded. The native
unit's inactive-BITSYNC connection and original symbolic schedule are checked.

The cold-cache and EVENT abstractions remain conditional theorem dependencies.
Their complete source/image inventories and actual accepted safety/cover/control
records must match unchanged. Every prefix assertion is re-proved by the fresh
whole named graph. No historical prefix hardware PASS is transferred. Native
L1 replaces the abstraction only in the finite native read witness.

## Preserved obligations

| Stage | Safety and covers | Original semantic controls |
|---|---|---|
| First command | Unbounded induction; read/write/nonmatch endpoints | blocked TX, wrong command, missing producer release |
| First read command | Unbounded induction; read/write/nonmatch endpoints | blocked cached reply, wrong forward, missing read release |
| First ACK release | Unbounded induction; read/write/nonmatch endpoints | suppressed ACK, own ACK publication, wrong forward |
| First read byte | Unbounded induction with symbolic address/pauses; three separately scheduled read/write/nonmatch covers and wire decoding | wrong last bit, own-read publication, short read |
| Pad owners | Unbounded induction; decoded complete read with actual mux/feedback checks | stolen owner |
| Native read witness | Finite decoded read with actual L1, seven SRAM accesses/returns, mux and native pointer/cache/return endpoint | No unbounded theorem claimed |

Twelve preservation/source-binding tests and three decoder guard tests pass.
All six original prepared source/config/ROM graphs are byte-identical, and all
13 original semantic controls prepare successfully. The original scripts and
historical reports remain unchanged. Required witness-role and completed-read
checks are retained; an address-prefix-only trace cannot count as a read byte.

The separate formal workflow uses the fresh runner with the existing six-entry
matrix and two-job concurrency. A330-minute job ceiling allows multiple task
stages and artifact upload; each solver stage has2400 seconds, increased from
the original900. Long complete-transaction history proofs retain their separate
two-hour budgets and remain untouched. Official template workflows are unchanged.
Fresh cloud success and independent artifact review are required. This work
repairs the source-bound CI chain, not the remaining complete/general I2C or
compiler/timing composition. Phase4 remains3/9.

## Fresh accepted result

[Formal49044166729](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49044166729)
is green on77788e1d. The [independent acceptance](phase4_i2c_cold_refresh_acceptance_49044166729.json)
regenerates every named graph and task configuration, checks the current source
context and unchanged abstraction dependencies, and recovers actual induction
success, covers and13 semantic FAIL/VCD controls. Wire/mux/native-memory
decoders are rerun; all required read/write/nonmatch roles are present.
Five conditional prefix inductions and one finite native read witness are
accepted. This repairs the stale source-bound formal CI chain. It does not
complete/generalize I2C or close L5b.
