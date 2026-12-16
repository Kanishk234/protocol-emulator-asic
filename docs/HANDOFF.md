# TRIPWIRE handoff — December 16 UTC

## Current state

Phase 4 is 3/9 on `fix/bs-flag-current`. All nine workflows on c1b30606
passed. Check CI separately for the checkpoint containing this update.
The qualified hardware and physical configuration are unchanged.

[Cold read admission](reports/PHASE4_PROOF_GATE_MAP.md) passed induction
in 49174635414 and both wrong expectations produced the intended assertion
failures in 49175969079. All 336 single-pause simulations reached drained
idle. Next prove the second byte, NACK and STOP for arbitrary pauses.
Keep the other L5b obligations and compiler comparison open.

The [matrix audit](reports/PHASE4_PROTOCOL_MATRIX_AUDIT.md) records the
fast arbitration and longer SPI RTL passes. Functional runs 49139185949
and 49163258475 finished successfully. Artifact review remains partial.
Seven full-pin and 1,259 chip toggle directions remain unresolved.
Finish proof and coverage before selecting a freeze revision.

## Earlier checkpoints through December 13

The reset extension in 49174635363 passed both simulators. Two additional
falling directions leave seven full-pin gaps. See the
[reset receipt](reports/phase4_status_queue_49174635363.json).

The [chip padding review](reports/PHASE4_CHIP_BOUND_REVIEW.md) explains 108
directions, leaving 1,259. The [arbitration timing probe](reports/PHASE4_PROTOCOL_MATRIX_AUDIT.md)
passed recovery but measured 116 clocks per bit. Admission 49173168468 passed
cover and diagnostic, then hit the same premature marker in induction as
49172645184. Review the marker correction in run 49174635414 before claiming
admission. SPI and BITSYNC follow-ups are 49174635547 and 49174635363.

Run 49173594214 adds six full-pin hits, leaving nine. See the
[review](reports/PHASE4_FIXED_DIRECTED_COVERAGE.md). Admission 49172645184
passed cover and reset diagnostic but induction started with a premature
admission_checked marker and ended with a solver error. The new assertion
requires the prior command acceptance. Follow-ups exercise status reset
and SPI memory half-period 32. Earlier queue snapshots are historical.
Ten completed protocol jobs from run 49139185949 now have a
[partial review](reports/phase4_protocol_jobs_49139185949.json). Both
simulators passed the same 68 RTL cases. The 1 MHz arbitration and SPI
target maximum-rate gaps remain open. Both admission proofs were running
at this checkpoint. Earlier queue snapshots below are historical.
The four cold SRAM alignments can be reproduced with
`python scripts/ci/phase4_i2c_rotation_replay.py`. All four reached STOP
and drained idle with 14 reads. The new BITSYNC status queue case passed
Icarus. Review cloud counters before updating any coverage totals.

The next admission experiment asserts the SRAM state for each rotation
slot. Four finite native reset replays reached admission and completed the
full cold read with 14 requests each. Slot 1 issues the entry read, slot 2
returns 299, and slots 3 and 0 have RPC 299. The earlier fixed-slot assertion
was too strong. Run 49172645184 covers the preceding weaker check. Require
separate induction evidence for the new assertions. The D-198 timing and
compiler obligations remain open.

The workflow trigger changes are published on `fix/bs-flag-current`.
On `5d5deb62`, formal, lint, test, docs and repo-audit passed. Unit was
running. The functional matrix had 4 completed, 3 running and 53 queued
jobs at the latest poll. These results apply to the candidate branch.

The first eight functional-matrix jobs from49163258475 now have reviewed
artifacts. Both simulators agree on lane, channel, full-pin and SRAM rotation
bins across 128 passing test executions. See the
[partial receipt](reports/phase4_functional_partial_49163258475.json).
The other 52 jobs were queued at that review. The wider protocol matrix and
remaining full-pin and chip toggle reviews are still open.

Both full I2C transaction-history jobs in
[49151975600](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49151975600)
hit the 7200-second solver limit. The downloaded graphs, task config and
snapshots were independently checked. Read was checking base frame 57 and
attempting induction at step 17. Write passed the depth-64 base case and
was attempting induction at step 15. Neither returned a full proof or
counterexample. The proof map names the next composition boundary.

I2C read admission49171425416 reached its cover and passed the 32-clock base
case. Induction found a trace with the entry SRAM request preceding TX
admission, followed by an SMT sort error during trace reporting. The original
boundary fixed their order from one witness. The follow-up keeps native
service active and checks the first request's address and read direction
independently of TX admission. It also adds a reset-reachable 260-clock
diagnostic. The [follow-up run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49172645184) was queued at the last check. No induction result has been accepted for either experiment.

Phase4 is **3/9**. Main remains8d2a95c3. Current consolidated work is on
**fix/bs-flag-current**, including both qualified RX/BITSYNC fixes and all
verification work. Primary workspace is now on this branch; ignored evidence
and the pre-existing untracked tt link are preserved. Scoped commits/pushes
were authorized for this session; future sessions must check their authorization.

Read [the proof-gate work map](reports/PHASE4_PROOF_GATE_MAP.md). L5b is the
only OPEN dedicated program-proof gate; reaction/isolation is already checked.
Coverage/matrix, same-head required FPGA build, final freeze GDS/AREA,
release/tag and frozen Pages/viewer remain separate open items. FPGA work is
deferred while proof/coverage gates are active. The current checklist and D-022
still name a Basys 3 build; the user reports the available board is likely
PYNQ-Z2. Reconcile this at the freeze gate with a DECISIONS proposal before
changing the target or claiming that gate passed. No board test is required.
Optional Hardcaml and expanded CAN remain approved-deferred.

Latest hardware/proof source checkpoint is27d8e23b on fix/bs-flag-current;
later commits only add review tooling and evidence/docs. The new source-bound I2C
second-read attempt adds an assertion tying the observer's seven initial SRAM
reads to actual native memory completion; it adds no assumptions.
Run49151975576 has its reachable witness and diagnostic PASS. Its induction
TIMED OUT at1800s on induction step0; the source/config-bound timeout review is
in [phase4_i2c_second_read_timeout_49151975576.json](reports/phase4_i2c_second_read_timeout_49151975576.json).
This is neither PASS nor a counterexample. The 450-clock full transaction
decoder and all four actual controls did pass independent review; see the
[finite receipt](reports/phase4_i2c_read_transaction_finite_49151975576.json).

The full-graph ABC PDR run49151975581 also completed with TIMEOUT at
2400s in both jobs. No unchanged rerun is planned.
Fresh native-controller49152664604 and next-read-command49152676952 have all
four formal stage jobs completed successfully, including unbounded induction,
diagnostics, decoded covers and mutation controls. The native-controller
artifacts were downloaded and passed the independent source/config/log/witness
review locally; its compact receipt is
[phase4_i2c_native_controller_acceptance_49152664604.json](reports/phase4_i2c_native_controller_acceptance_49152664604.json).
The next-read-command artifacts were also independently reviewed locally and
accepted; see [its compact receipt](reports/phase4_i2c_next_read_command_acceptance_49152676952.json).
The manual artifact-review workflow was added at a560928d; these two exact
reviews were performed locally from the downloaded artifacts after cloud
dispatch calls failed intermittently.
Warm positive49141224975 is accepted only for the stated bounded internal
schedule; no unbounded induction or named-rate timing is implied. Corrected warm fault
recovery49148399984 ended its replay step with runner shutdown/exit143 while
checking frame1081; no replay artifact was uploaded or accepted. The shutdown
cause is not established; last resource telemetry showed roughly2.36GB memory
available, which is not enough to attribute the shutdown to OOM. Cold wrong-store
recovery49147318988 completed successfully and is now independently reviewed;
prior recovery49074081458 has a separate accepted replay receipt.

At27d8e23b, docs49151975584, lint49151975559, test49151975777 and
repo-audit49151975649 succeeded; unit49151975662 is active, and formal
49151975781 plus phase4-functional49151975589 are queued. Read/write history
graphs were regenerated locally in prepare-only mode, without running a solver;
repo audit and `git diff --check` pass. The carrier timer proof49147319059 and
independent counter mapping remain accepted: two full-pin directions are
explained (17->15), with no new hits and no lean/chip credit. The corrected
warm-recovery checker validates hashes
at the recorded source revision; previous failure49147318949 was a source-check
failure before replay. The original warm fault run ended in witness-conversion
ERROR, not an accepted native trace. Two-source BITSYNC exclusion remains a
counterexample, while only the narrower `!st_third` property is accepted.
The artifact-review workflow passed local repo audit, but cloud dispatch has
not yet succeeded because the GitHub API is intermittently unavailable. No Phase4 gate has changed;
Phase4 remains3/9. No RTL/physical/FPGA change.
Untracked root `tt` is preserved.

## Proof status and immediate next step

- Qualified-source native first-controller48948411856 and next-command
  48948411948 have independent unbounded acceptance within their cold scopes.
- Full cold two-byte read/STOP49010610683 has an independently accepted
  450-clock BMC, decoded wire/native SRAM/STOP/idle witness and four actual
  FAIL/VCD controls on71bd43c7. Its plain induction still fails on observer
  count provenance (native RPC304 with total_reads0); no unbounded claim.
- Complete cold A0/07/A5 write/page-wrap/STOP49005430154 has independently
  accepted650-clock BMC, decoded complete witness and all three exact controls
  on e7e81178. No unbounded/generic-write claim.
- Both complete-graph ABC PDR49010610866 trials TIMEOUT at2400 seconds.
  Raw logs/timeout/config/source records are retained; neither is PASS or an
  accepted real counterexample. Do not repeat unchanged attempts.
- New **transaction-history** induction retains the complete original graph,
  native/compiled sources, protocol assertions and assumptions. Only asserted
  RPC/request-count, wire-sample and completion history is added, with depth64.
  Eight actual fixed/paused/address-branch replays and preservation tests pass.
  Both Z3 jobs49018335133 timed out at2400 seconds; basecase reached47
  (read), induction was still solving32/30. No proof accepted. The next cloud
  attempt uses Bitwuzla on byte-identical graphs and task options; four
  preservation tests pass. User requested a longer budget:7200 solver seconds,
  140-minute jobs. Both attempt1 jobs49042048189 were interrupted by GitHub
  runner shutdown/exit143 before returning a proof result; uploads skipped.
  Attempt2 also failed: both hosted runners lost communication, no proof
  artifacts retained and job log blobs unavailable. CPU/memory/network are
  possible annotation causes; actual cause unknown. No solver result accepted.
  Z3 history49059995479 also TIMEOUT7200s on unchanged64-step graphs:
  read base assertions55/induction23, write base assertions63/induction21.
  Exact regenerated graph/config/snapshot timeout receipts are recorded.
  Final live samples show about1.2GB per solver and12–14GB host memory
  available; no memory exhaustion established. No unchanged retry.
- New generic cold-write graph quantifies all65536 pointer/data byte pairs,
  retains original native graph/oracles, and requires actual completion by
  clock640 in a650-clock fixed-schedule BMC. Nine native Icarus edge cases
  PASS655 clocks, preservation test PASS. Generic49052115195 wrong-store
  control is independently accepted: actual native pointer130/address162
  writes5 instead of4 at clock425. Positive bit-level task TIMEOUT7200s
  while checking step501/650; no theorem accepted and no counterexample
  returned. Word-level comparison49060965106 on the same obligation also
  TIMEOUT7200s at assertions422 for both tasks. Actual SMT
  model is2.29MB/460 assertions versus6.78MB for bit-level: smaller did not
  improve progress. Exact source/config/snapshot/metrics timeout review is
  recorded. Next comparison uses ABC SAT bmc3, changing only the engine of
  the original bit-level650-clock/deadline640 graph. No unchanged retry or
  unbounded claim.


New warm readback integration is now implemented (not just planned): cold
write/STOP, warm A0/pointer restore, repeated-START/A1, actual stored data,
NACK/STOP/drained idle without reset. Native L1/fabric/guard/pins/owners and
the same mutable SRAM word stay live.27 native replays pass across nine
byte pairs at internal, exact1MHz and400kHz warm schedules; raw SDA setup
and high-phase transition assertions also pass. Wrong SRAM return yields
actual native DATA70A4 and wireA4 instead ofA5 in the debug control.
Cloud49054413965 checked all65536 pairs at the internal schedule with1500-clock
BMC/completion-by1490 and a real formal readback fault control. Both TIMEOUT
at7200s: positive last checks assumptions513, control assertions463. Exact
regenerated native/config/snapshots and actual timeout log hashes are reviewed
in phase4_warm_timeout_bounded_49054413965.json and
phase4_warm_timeout_control_49054413965.json. Neither reaches warm readback;
no theorem or formal fault witness is accepted. Do not repeat unchanged.
Word-level generic comparison and Z3 history have also timed out; see above. Read
reports/PHASE4_I2C_WARM_READBACK.md.

Prepared independent warm artifact reviewer checks complete source inventory,
exact regenerated graph/config/compiled inputs, actual solver completion and
the full bounded horizon. The fault decoder requires a native warm read of
the previously stored word and its actual next-clock XOR1 return. Seven guards
reject unrelated/cold/correct-return/no-store/discontinuous/stale evidence.
No symbolic result accepted merely because this reviewer is ready.

Eight additional native warm command-window cases now check actual command
takes before response falls, ACK setup and hold throughout SCL-high, plus
34 measured periods at exact1MHz/400kHz. With shorter START holds13/30,
ACK command lead is18–20/53–55 clocks, ACK setup22/62 clocks, and read-data
command lead47/122 clocks. All four byte pairs pass per profile. Cold prefix
remains accelerated; this is finite native integration evidence, not general
symbolic composition. Read phase4_warm_command_window.json.

Eight additional source-bound native stress cases also pass at shorter warm
START/repeated-START holds:13 clocks at1MHz and30 clocks at400kHz, preserving
all actual readback/SDA/endpoint assertions. This does not relax any accepted
formal premise; it is finite evidence for tightening the remaining40-clock
START assumption in future profile composition.

The word-level SMT comparison used the same generic cold-write
BMC/control. It removes only explicit techmap before SMT (native/firmware/
assertions/assumptions/solver/bound unchanged). Both tasks49060965106 timed
out at step422 with2.29MB/460-assertion models; no theorem or actual fault
counterexample accepted. No empty-model acceptance. Read
reports/PHASE4_I2C_WORDLEVEL.md.

Broader reads/writes, queued/later memory, warm/repeated/recovery composition,
400k/1M full-program ACK/SDA premises and compiler reconciliation remain open.
Both aggregate compiler composition flags remain false. Fresh qualified-source
UART/SPI audit49044166729 checks source/pin/slot/register/constants, compiler
report and actual solver config/snapshot/log/status/controls. Maintained UART
256-frame wire/decoder acceptance passes. Their conditional source review is
complete at this checkpoint; no unrestricted rate/conformance/freeze claim.

Formal49044166729 is green. All six original conditional-prefix stages are
freshly regenerated; independent review accepts five unbounded inductions,
all original covers and13 actual FAIL/VCD controls, plus the finite native
L1 wire/SRAM witness. Only unchanged cache/EVENT abstraction theorems are
used; historical prefix hardware PASS is not transferred. Read
reports/PHASE4_I2C_COLD_REFRESH.md and reports/PHASE4_UART_SPI_SOURCE_AUDIT.md.


## Coverage and matrix

All12 targeted native cases49013040430 pass both simulators/FULL settings;
independent review verifies422 identical baseline inputs, exact overlay/Git
bindings, raw hashes/XML/witnesses and pinned Verilator5.049 native identities.
Fifteen newly exercised zero directions per component are accepted. Remaining:
**full-pin7, lean-pin0, chip1259**. Original denominators/counters stay intact;
no chip/per-instance wildcard credit is transferred. Line coverage987/990.
Read reports/PHASE4_FIXED_DIRECTED_COVERAGE.md and the new source-bound receipt.

Protocol matrix remains open, including1MHz arbitration and SPI target maximum-
rate reconciliation. PERIOD50 cannot be substituted into the existing arbitration
image: all eight unchanged model loss/recovery tests fail. Negative probe is
recorded; this is not a newly established RTL defect or a requirement waiver.

Independent-model trace now diagnoses the PERIOD50 stall at loss bit1:
SCL rises149, U1 WAIT arms160 with synchronized SCL already high and stays
waiting. PERIOD124 arms170 before rise171 and returns ERR1 correctly.
The compiled bit routine has26 steps, at one step per four clocks, so this
routine-per-bit structure cannot sustain50 clocks per bit. A faster firmware
path and measured timing are needed; no hardware change is established.
Read phase4_arbitration_wait_diagnostic.json and BUGS.md.

Five new full-unit BITSYNC tests pass both cloud simulators49066381695:1040-bit readback
statuses, real subscriber/status backpressure, longest response/armed JAM and
sixteen SE0 plus J. New separate cloud workflow phase4-bs-remaining uses exact
qualified7c75db9e with explicit test overlay and pinned baseline Verilator.
Independent reviewer reproduces the original parent chain and accepts72 new
exact native directions: full97->25. Full totals1393 exercised/55 explained/
25 unresolved of1473 original zeros. No chip credit transfers; chip1369 stays.
Read reports/PHASE4_BS_REMAINING.md. Heavy coverage compilation stays in cloud.
Native retained-BITSYNC proof49071933968 is independently accepted: unbounded
PDR2.270s, both covers12.493s, bad-reset/retained-word actual FAIL/VCD controls
3.272/3.622s. Exact source/cache/reset/instance mapping explains six further
directions: full25->19. Full now1393 exercised/61 explained/19 unresolved of1473.
No new hits or chip transfer. Read reports/PHASE4_BS_RETAINED_STATE.md.
An exact U0 BITSYNC mapping review accounts for six additional chip zero
directions (two each for w[15], wn[4], q_clash), with no new hits: chip
unresolved1375->1369. Qualified FULL/cache/config/reset wiring is checked
against the accepted component theorem; no component traffic is transferred.
See phase4_chip_bs_bound_review_48892549945.json. Cloud PDR49141912651 and
independent exact-artifact review prove native `st_third` unreachable after
reset under arbitrary static configuration and operational inputs. This does
not prove `st_second` unreachable: attempt49140793157 has a real two-event
counterexample. Exact full-pin/U0-chip mapping explains two additional
transition directions in each scope (full19->17, chip1369->1367), with zero
new hits. Read reports/PHASE4_BS_STATUS_EXCLUSION.md. Integrated workflow
recheck49143012576 is pending; it does not replace the reviewed49141912651
artifact.
I2C ABC SAT49071933979 has independently accepted650-frame positive BMC in
990s for all65536 pointer/data pairs, actual native/compiled graph and
completion by640. Read phase4_generic_abc_bounded_acceptance_49071933979.json.
Its wrong-store engine finds output178 at frame426 in362.33s, but
pinned aiw2yw crashes on unmapped inputs and SBY ends ERROR/no VCD. That
control is not accepted. Original workflow conclusion is failure because of
this converter ERROR. Separate workflow
abc-witness-recovery will use the same pinned smtbmc direct AIG reader to
check witness sufficiency, replay actual native FAIL/VCD and decode the store;
no ABC search rerun, source/premise change or original ERROR relabeling.
Read phase4_abc_converter_error_49071933979.json and BUGS.md.
The accepted positive result remains a fixed-schedule cold single-write
theorem, not unbounded/warm/full L5b.
Recovery49073447800 stopped before solving on legacy-reader ninitff metadata.
New adapter removes only that one non-signal metadata row, keeps all semantic
mapping rows byte-identical, rejects unknown rows, and retries native witness
validation without rerunning ABC. Recovery49074081458 is independently
accepted: witness constraints force the assertion failure and pinned native
replay produces an actual decoded VCD (clock425, pointer0/address32,
expected0/actual1). The original wrong-store ABC run remains ERROR because
its converter crashed; the separate control recovery does not change that
status. See phase4_abc_control_recovery_acceptance_49074081458.json.
The demonstrated SAT improvement is now applied to the unchanged original
1500-clock warm readback obligation, via separate i2c-warm-abc workflow with
same all-byte quantification, native source/oracles/assumptions/deadline1490
and wrong-readback control. No new warm proof accepted in advance.
Published source2db85bae: witness-recovery retry49074081458 succeeded and is
independently accepted. Warm SAT49074081502 completed with failure in both
jobs. Archived artifacts are now inspected and source-reproduced: all-byte
positive ABC BMC timed out at7200s on frame1274/1500; no theorem. The
wrong-readback ABC task found output228 at frame1081 after4698.97s, then the
pinned witness converter failed on unmapped legacy inputs and SBY ended
ERROR/no VCD. Neither is accepted. Exact summary:
phase4_warm_abc_failure_49074081502.json. A separate pinned direct-AIG replay
recovery is running in cloud as49140072091; its original graph passes local
verify-only provenance checks. Cloud witness sufficiency and native FAIL/VCD
replay remain required. BITSYNC proof rerun49140793157 is queued after an
infrastructure-only install failure. The warm all-byte positive is being
retried once at the same graph/bound with a18000-second cloud budget because
ABC was progressing near completion at the prior two-hour cutoff. No local
solver/watcher running.
Its independent acceptance path now permits only the exact engine-line change,
requires a nonempty actual AIG assertion model and full650-frame engine
completion for positive acceptance, and decodes the same native wrong-store
VCD for a control. Unknown engines/recipes and stale outputs are rejected.

Minimum declared warm SCL-high native cases pass all8: 1MHz high13/low37 and
400kHz high30/low95, four payload pairs per profile. ACK command lead is6-8
clocks at1MHz and23-25 at400kHz; SDA setup is34 and92 clocks respectively.
This is finite timing evidence, not all-payload proof or a changed formal
premise. See phase4_minimum_warm_windows.json.

New pending-path tests pass six native Icarus cases: future SHIFT, ordered RX
restarts with sixteen samples and exact32768-tick cursor backpressure/recovery.
Cloud49041973647 passes12/12; independent exact-counter review accepts seven
new exercised directions per component. No chip transfer. Native RX framing
49042540358 unbounded PDR PASS, both covers PASS and both semantic controls
FAIL/VCD are independently accepted. Exact component mapping explains eight
framing directions in each pin unit; existing pt/ps state proof explains the
last lean pl_zero fall. Six explicit zero-extended BITSYNC directions are also
explained. Lean component review is complete; full/chip/matrix gate remains
open. These are explanations, not new hits; no chip transfer. Read
reports/PHASE4_PIN_BOUND_REVIEW.md.

Chip source/proof review now independently accounts for71 additional exact
aggregate zero directions: qualified parameter/cache/reset/config mapping,
universal ordinary RX bound, Boolean/tag/unsigned/encoding identities. Count
each shared native record once; no per-instance hit inference or component
traffic import. Source/proof explanations now868, exercised original chip
zeros remain1565, unresolved1367 of3800. Read
reports/PHASE4_CHIP_BOUND_REVIEW.md.

## Hardware and working rules

Qualified physical source remains7c75db9e: official GDS48824673378, extracted
signoff48864969178, exact-netlist protocols22/22 and showcases28/28, accepted
fixed-source100M48866091242. Preserve the qualification manifest and reviewed
SRAM/Magic policy. No new RTL/config change or GDS request in this checkpoint.
These results do not by themselves select/accept the final freeze revision.

Use project .venv; append OSS bin to PATH. Heavy solvers/sims/GDS stay in cloud.
The read scope smoke explicitly installs distribution Icarus12; OSS Icarus14
rejects forward declarations in the instrumented fixture, so that failure was
a frontend mismatch. Qualified gate replay still requires matching TT Icarus13
and the exact artifact/PDK/model inputs, validated before use.

No local solver/watcher was launched. Important ignored data stays in primary
build/cloud-* and build/transaction-history-smoke/. GitHub API quota was
exhausted until19:31:42UTC and is restored; avoid rapid repeated polling.
/tmp/tripwire-bs-flag-current remains the preserved a48d2bc0 evidence snapshot;
/tmp/tripwire-pin-remaining-candidate is exact7c75db9e with the known test overlay.
The detached merge-review worktree remains available; no unexplained files removed.

## Earlier checkpoint history — historical, superseded by current state above


## Latest accepted results and next complete-transaction proof attempt

Targeted coverage49013040430 passes12/12 across FULL0/FULL1 and both simulators.
Independent exact-identity review accepts15 additional exercised directions per
component: full133->118, lean31->16. All422 baseline inputs and pinned5.049 tool
match; overlay/orchestration, raw hashes, XML/witnesses and parent reviews are
revalidated. No denominators/source explanations changed and no chip transfer;
chip1446 and protocol matrix remain open. Read the source-bound receipt
reports/phase4_pin_remaining_review_49013040430.json.

Read49010610683 has a fully accepted refreshed bounded package: decoded complete
read/STOP,450-clock BMC and all four actual FAIL/VCD controls. Its unbounded
induction remains failed; source-bound receipt preserves the exact71bd43c7 scope.

Separate transaction-history induction adds asserted native RPC/request-count,
wire-sample and completion provenance, retaining every original oracle and
assumption and increasing induction depth32->64. Eight native fixed/paused
replays pass, including legal non-read branches and terminal tails. This is an
attempt on COMPLETE cold read/write graphs, not another first-byte lemma.
Read reports/PHASE4_I2C_TRANSACTION_HISTORY.md. No proof accepted until actual
cloud success/review; parallel PDR graphs are unchanged.

After GitHub quota reset, both PDR49010610866 artifacts were downloaded:
read/write each TIMEOUT at2400 seconds, no proof or accepted real counterexample.
Raw timeout receipts/log hashes are checked and committed as a failure record.
No unchanged PDR rerun. New asserted-history induction is the next attempt.
GitHub access is restored; no artifact-inspection block remains.
Phase4 remains3/9; no hardware, physical policy or official workflow changes.

## Proof-gate layout and workspace

Read reports/PHASE4_PROOF_GATE_MAP.md for the full L5b work breakdown, evidence,
remaining I2C composition/compiler/source obligations and other Phase4 gates.
L5b is the only OPEN dedicated program-proof exit gate; reaction/isolation is
already checked off. Coverage/matrix is still open, so the remaining work is
not only freezing and FPGA. Basys3 is a build/timing gate, not a board test.

The primary /home/younix/protocol-emulator-asic workspace is now on
fix/bs-flag-current, fast-forwarded to published verification work. RX1553d1f5
history, ignored evidence and the untracked tt link are preserved; main remains
8d2a95c3. The isolated merge/review worktree remains available. No physical
sources changed during workspace alignment.

## New dynamic-coverage checks while whole-transaction proofs run

Whole-transaction ABC PDR49010610866 is running for read and write. Read
49010610683 has its witness PASS; system-Icarus scope replay passes both positive and negative controls. Its
induction now fails again on read-count provenance, with reset basecase PASS;
this is not accepted. Both PDR jobs remain running at the last check.
No unbounded complete-transaction acceptance yet.

Three new normative pin cases pass locally on both FULL0/FULL1, including the
collector on an isolated exact7c75db9e candidate with separately bound test
overlay. TX checks375 bits through a full1/256 residue carry, both orders,
exact waveform/take clocks; RX checks simultaneous linked/manual sampling,
one DATA publication, sticky OVERRUN and clear. Separate cloud campaign will
run both simulators and pinned5.049 counters, without restarting the baseline.
Read reports/PHASE4_PIN_REMAINING_PATHS.md. No new counter-hit claim until exact
native-identity review; remaining133 full/31 lean/1446 chip stays unchanged.

Temporary /tmp/tripwire-pin-remaining-candidate is exact7c75db9e with this known
untracked test overlay, used only for source-bound native collection. The
preserved older /tmp/tripwire-bs-flag-current snapshot is untouched.
Phase4 stays3/9; no RTL/configuration/signoff changes or new GDS request.

## Latest complete-write acceptance and alternate unbounded engine

All three formal write controls49005430154 are independently accepted against
the matching650-clock passing baseline and decoded complete transaction.
The updated receipt includes exact single mutations, unchanged native inputs/
task settings and actual FAIL/VCDs. No unbounded/generic write acceptance.

Current write49006867903 induction fails after its basecase passes; converter
sort error remains unaccepted. Read49009177155 induction never reaches a solver:
the smoke fixture selects OSS Icarus14, rejecting forward declarations. Own
workflow now installs distribution Icarus, matching native RTL CI; qualified
RTL and solver graphs are unchanged. Local three-address/two-control replay
passes. Do not describe that CI frontend failure as a new induction result.

New i2c-transaction-pdr cloud research tries ABC PDR on both existing COMPLETE
transaction graphs. Only the engine changes; bytewise source/premise identity
is regression-checked.40-minute solver/50-minute job limits, pinned suite and
raw checkpoint evidence; actual PDR PASS and independent acceptance still
required. Read reports/PHASE4_I2C_PDR_RESEARCH.md. No new hardware or GDS run.
Phase4 remains3/9; generic/warm/repeated/recovery/compiler and coverage gaps open.

## Completed bounded write review

The650-clock whole-write BMC49005430154 now PASSes and is independently
accepted against the exact e7e81178 witness/source snapshots, task settings,
raw hashes and complete assumptions/assertions through step649. The updated
reports/phase4_i2c_write_transaction_finite_49005430154.json retains the same
historical source and includes this matching bounded safety result. Actual
formal fault controls remain pending; no unbounded/generic-write claim.

## Current work after the next cloud review

Fresh cfc0fcd2 whole-read49006867933 witness passes; its induction fails on a
real harness scope error: the newly added total_reads7 assertion also applies
to legal write/nonmatching addresses. Corrected it to the read branch and added
a native A1/A0/A2 smoke check with eight terminal clocks. All three corrected
cases pass; restoring the old oracle gives seven intended failures for each
non-read case. Logged in BUGS. No accepted proof is relabelled and no RTL changes.
Whole-write49006867903 witness passes; its induction/BMC/controls were still
running at last check. Prior pending stages remain explicitly unaccepted.

Fresh coverage addendum revalidates exact parent evidence and explains22 more
component zero directions. Full-pin remaining138->133; lean48->31. Source
explanations are not exercised hits; chip1446 and all denominators unchanged.
Read reports/PHASE4_FIXED_DIRECTED_COVERAGE.md and the source-bound addendum.

The missing1MHz arbitration row cannot be closed by settingPERIOD50: all eight
unchanged model loss/recovery checks fail. Source-bound negative-probe receipt
and ignored raw tracebacks are retained. This is an unqualified firmware/test
setting, not evidence of a newly found RTL defect. No tests/oracles weakened.
Phase4 remains3/9; no new physical run is required for these verification changes.

## Latest evidence review and pending induction repairs

Qualified-source next-command48948411948 is now independently accepted:
unbounded induction, reset BMC, decoded native ACK-to-next70FF command and
both actual fault controls, with exact regenerated graph and stage snapshots.
Receipt: reports/phase4_i2c_next_read_command_acceptance_48948411948.json.
This ends at command admission, not the next wire byte or whole L5b.

Complete native cold-write witness49005430154 on e7e81178 is independently
decoded: A0/07/A5, target ACKs,16 actual SRAM accesses and exactly oneA5 write
to39, page pointer7->0, cacheFF, real STOP multicast and drained idle. All native
instrumented primitives and compiled images regenerate exactly; eight corrupt
trace variants are rejected. Receipt: reports/phase4_i2c_write_transaction_finite_49005430154.json.
This is finite witness acceptance only; write650-clock BMC and three formal
controls were still running at last check. It is not unbounded write acceptance.

Both whole-transaction induction trials failed, with basecase passing and a
witness-converter sort error after induction failure; neither is accepted.
Read49004810348 invents second_nack_age16 before second-command completion;
write49005430154 invents three ACK commands and prior accesses before its pointer
phase. Added asserted timer/count/STOP/terminal history, preserving all previous
assertions and assumptions. Local debug still completes read at402 clocks and
write at549 without assertion errors. Fresh cloud results remain required.
Read49004810348 bounded450-clock BMC and witness pass; formal controls pending.
No RTL/configuration change, new physical defect or additional Phase4 exit gate.

## Active whole-transaction work

Whole-read assertion repair965cf0b9 and qualified-source acceptance receipts
are published at6566c41d. Fresh run49004810348 has its witness PASS; diagnostic,
controls and unbounded induction remain pending as last checked. Do not claim
induction repaired until actual matching-source results are reviewed.

A complete native cold-write harness is prepared for cloud CI: A0/pointer07/
dataA5, actual SRAM write to39, page wrap to0, ACKs and STOP/drained idle. Local
fixed-advance debug reaches all final assertions at549 clocks without errors;
all three separate design mutations cause assertion failures. Full881 helpers
and strict repo_audit pass. Read reports/PHASE4_I2C_WRITE_TRANSACTION.md. This
is a local finite debug checkpoint; cloud proofs and independent decoding remain
pending. No RTL/configuration change, new GDS request or closed exit gate.

## Fresh qualified-source proof checkpoint

Published consolidated source e6bec0ac has independently accepted native
first-controller proof48948411856 and complete finite two-byte read/STOP
package48948411944 on the qualified combined RX/BITSYNC hardware. Both ACK/NACK
covers, reset BMC and two native fault controls were checked for the first
controller. The complete read includes450-clock BMC, independently decoded
wires/SRAM/STOP/drained idle and all four actual FAIL/VCD controls. Receipts:
reports/phase4_i2c_native_controller_acceptance_48948411856.json and
reports/phase4_i2c_read_transaction_finite_48948411944.json. These are actual
fresh qualified-source runs, not transferred historical RX-only results.

Next-command48948411948 is green but independent acceptance is still pending.
Whole-read unbounded induction48948411944 fails: the earlier preserved
induction trace48945699243 starts with total_reads14 before the first controller
response. Added asserted native request-order/count history for a fresh run;
no new assumptions, removed assertions or RTL changes. This fix is unproved
until cloud stages pass. Writes/warm/repeated/recovery/general reads remain open.

Other e6bec0ac CI: test/unit/lint/docs/repo-audit PASS; formal fails in six old
cold-prefix jobs because their old source receipts reject src/trw_pin_bs.v.
Those conditional proof chains need fresh source qualification; do not bypass
the guard or call the complete formal workflow green. Functional fails only
at Icarus installation in long_period_lean: Microsoft package-server403 before
any test. All other functional jobs pass. No new logic/physical defect is
established. No duplicate GDS was launched. Phase4 remains3/9.

## Current work branch after consolidation

All current work is being consolidated onto **fix/bs-flag-current**: both RX/
BITSYNC fixes, the exact qualified physical manifest, latest I2C verification
sources, coverage evidence and documentation. Main remains8d2a95c3. The older
fix/rx-phase-reset-current1553d1f5 branch is retained as an RX-only proof-source
checkpoint. Use this BS branch for new work; do not infer hardware from its
legacy name. Phase4 remains3/9.

The audited merge has all880 helpers and strict repo_audit passing. Hardware,
physical configuration and official workflow jobs exactly match the qualified
BS parent; publishing to that parent branch changes no GDS-trigger inputs.
No duplicate hardening is required. Full freeze GDS still remains a later gate.

Existing RX-only proof receipts retain their exact historical input scope.
Fresh direct native first-controller/next-command/full-read proofs are enabled
on this qualified branch. Their input check permits only the known qualified
BS delta from the historical inventory, requires strict physical qualification
and unchanged EVENT projection theorem inputs, and then runs a NEW solver proof
on the actual current RTL. Native L1/fabric/pins remain real; no supplied memory
reply/take or new assumptions are allowed. No old proof is relabelled current.
Matching qualified-source proof acceptance remains pending actual cloud results.

The historical full cold-read/STOP903161e2 result now includes the complete
450-clock BMC, decoded transaction and all FOUR actual design FAIL/VCD controls,
all independently checked for exact mutations and unchanged task settings.
It remains a bounded fixed-schedule result, not generic I2C or qualified-BS
source acceptance. Remaining program-proof work includes writes, broader reads,
warm/repeated transactions, error recovery and compiler reconciliation.

## Consolidation and parent checkpoint history

## Consolidation review — December12

This isolated merge combines research1553d1f5 with qualified-hardwarea48d2bc0.
It has both confirmed RX/BITSYNC fixes, the exact qualified physical manifest,
latest proof/coverage tools and preserved histories from both parents. Main
has not moved. This is a merge review, not a freeze or newly accepted program
proof on changed hardware. Older RX-only proof receipts retain their original
source scope; affected chains need fresh matching-source validation. No
physical/config change beyond adopting the already-qualified BS fix.

## Parent checkpoint information (historical until consolidation is published)

Current checkpoint — December 12. Phase4 is **3/9**; no additional exit gate
is claimed. Hardware remains combined RX/BITSYNC7c75db9e, qualified on
`fix/bs-flag-current` (publisheda48d2bc0; same hardware).
Official GDS/precheck/gl_test/viewer48824673378, extracted timing48864969178,
exact-netlist protocols22/22 and showcases28/28 pass under unchanged policy.
Final-candidate100M48866091242 and fresh192-test/99.70%-line coverage48892549945
are independently accepted. No new RTL/config/GDS change in this session.

Fresh directed runs48939293933 and host-only48940158186 are independently
reviewed against exact candidate inputs and native counter identities. Latest
per-group inventories total96 tests. Host, lane and pad-owner baseline-zero
reviews are complete in their component scopes. Remaining unresolved directions:
full-pin138, lean-pin48, chip1446. The unchanged native lean-TX PDR result and
raw logs/witnesses were revalidated and mapped to exact aggregate identities;
source/proof explanations are not exercised hits or per-instance wildcard
coverage. The full coverage gate and wider protocol matrix remain open,
including 1MHz arbitration and native/qualified SPI maximum-rate reconciliation.
Read [the fresh review](reports/PHASE4_FIXED_DIRECTED_COVERAGE.md).

I2C now has an independently decoded **complete finite cold two-byte read**:
START/A1/address ACK/FF/controller ACK/FF/controller NACK/STOP,14 native SRAM
returns, STOP multicast to actual L1 and guard, both lanes idle and all inputs
drained. Matching-source903161e2 run48943045308 cover and450-clock BMC pass; [finite review](reports/PHASE4_I2C_READ_TRANSACTION.md)
checks actual wires, native producer sequence, tokens, SRAM and final state.
Its source-bound independent review is reports/phase4_i2c_read_transaction_finite_48943045308.json;
fault controls remain separate/pending. Older8cac8fbd evidence stays historical. It is not unbounded I2C
acceptance. Its digital schedule and proved EVENT
low-timestamp projection remain explicit; initial SRAM is FF/read-only.

Native48943045199 on903161e2 is now independently accepted: unbounded SMT
induction, both decoded ACK/NACK covers, reset BMC and two actual FAIL/VCD
controls. [Direct native acceptance](reports/PHASE4_I2C_NATIVE_CONTROLLER.md)
regenerates the entire current proof graph, validates exact stage/source/config/
log/status/snapshot/witness identities and confirms seven native SRAM returns
and real L1 controller consumption. This closes the native cold first-controller
integration, not second/later/warm/write/recovery or complete I2C. Earlier
RB0/RPC300/converter errors remain historical failures. Source903161e2 includes
asserted opcode/fetch-position and completed-routine history; its exact
composition audit48943045473 also passes. No RTL/config/physical change.

Full L5b/compiler agreement still needs later/general reads, actual writes,
warm/repeated transactions and recovery composition. The other open gates are
full coverage/matrix, selected-revision CI/Basys3 build, official freeze GDS<6h
with AREA, freeze tag/release and frozen Pages/viewer. No board/silicon evidence.
Research branch is `fix/rx-phase-reset-current`; main8d2a95c3 still lacks both
fixes. Preserve both worktrees and unexplained `tt`. Root research repo-audit
continues to reject its old physical manifest; use the separately qualified BS
checkpoint for physical acceptance. Do not transfer RX-only proofs to BS silently.

## Earlier December11 checkpoint notes (historical)

Current checked checkpoint (December 11): Phase 4 remains **3/9**. Combined
RX/BITSYNC hardware `7c75db9e` has passing official GDS/precheck/gl_test/viewer,
extracted timing, and independently reviewed exact-netlist protocols22/22 and
showcases28/28. Its100M refresh48866091242 is now independently accepted:
20×5M compared clocks, zero divergences. Fresh coverage48892549945 is also
independently reviewed:192/192 tests,987/990 lines (99.70%); toggle and wider
functional-matrix closure remain open. These are candidate results, not freeze.

The conditional cold first-byte/controller ACK-or-NACK composition is accepted
across five source-bound proof banks; its regenerating CI48928291464 passes.
Full I2C/L5b remains open, including later wire bytes, warm/write/recovery and
compiler comparison. Actual next cached reply->L0->TX work is implemented.
Run48907155515 exposed an overstrong pre-CALL assertion: the address slot may
still reserve O0 in state6 (pipeline0x88). The reset trace shows normal completion,
not an established RTL defect. Corrected only that assertion; native48928291481 and next-command48928291562 on6d2aff17 now pass
reset diagnostics, covers and controls. Induction still fails: invented O0/O1
reservations or f0 histories survive long pauses. Added asserted no-flag-writer/
no-O1 and completed-address-reservation history; fresh cloud checks required. No new physical/config change or GDS run is justified by this finding.

Research remains on `fix/rx-phase-reset-current`; main8d2a95c3 lacks both fixes.
The separately qualified `fix/bs-flag-current` keeps combined hardware and its
strict physical manifest. Research repo-audit still rejects its older physical
manifest as expected; that is not green final-revision CI. Preserve `tt`.

Earlier checkpoint notes below retain their original source/date scope.

## Current branches and checked results

- Main remains `8d2a95c3`; it does not contain the confirmed RX/BITSYNC fixes.
- Primary worktree `/home/younix/protocol-emulator-asic` is on
  `fix/rx-phase-reset-current`. I2C native-write research source is `de965f19`;
  newer review/docs commits retain that source. Revised wire-window proof
  source is `78febbf5`. This branch is published.
- Combined-fix branch `fix/bs-flag-current` is published at `7c75db9e`, in
  `/tmp/tripwire-bs-flag-current`. Its only hardware delta from the measured
  RX-only source is the confirmed generic BITSYNC `!f6` decision fix.
  Fresh full78/lean72 native tests pass on each simulator (300 function results).
  Preserve both worktrees; no speculative hardware/config change is pending.

**Physical:** RX-only official
[48714772345](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48714772345)
failed setup: worst−0.398676658526ns, two OD-config-to-fabric-last_seq paths.
Reported route/KLayout/LVS/antenna/power-grid counts are zero but do not qualify
setup. Read [the review](reports/PHASE4_RX_OFFICIAL_GDS_48714772345.md).
Combined-fix official
[48824673378](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48824673378)
passes all four official jobs (gds/precheck/gl_test/viewer). GDS took8270s;
final instance AREA1198260um² including filler; fast hold+0.129576353315ns.
Zero final reported timing/DRC/LVS/antenna/power-grid violations under unchanged
policy. Generic setupWS0 is not functional reserve. Read
[the source-bound review](reports/PHASE4_FIXED_OFFICIAL_GDS_48824673378.md).
Cloud read-only timing audit48864969178 PASS; independently checked report hashes
and exact official extracted-input hashes. Functional slow setup reserve
+1.104056ns (typ+7.908010ns, fast+11.621892ns).
[Timing receipt](reports/phase4_fixed_timing_48824673378.json).
Exact-netlist protocol replay48864973874 PASS22/22, independently reaggregated
from all four raw XML/receipt shards with identical source/netlist/model/decoder
identity. [Receipt](reports/phase4_fixed_protocol_replay_48864973874.json),
[independent review](reports/phase4_fixed_protocol_replay_review_48864973874.json).
Showcase replay48864979614 PASS28/28, independently reaggregated against raw
XML/receipts and209 candidate software hashes.
[Showcase receipt](reports/phase4_fixed_showcase_replay_48864979614.json).
Final combined-source100M lockstep refresh48866091242 is queued on7c75db9e.
Combined-fix branch is now published atd14ee188 with the accepted strict physical
manifest (same hardware7c75db9e); strict verifier and repo_audit PASS.
[Qualification receipt](reports/phase4_fixed_candidate_qualification.json).
The RX-only research worktree keeps its older manifest and correctly rejects
qualification. No freeze or new Phase4 exit gate acceptance.


**Newest integration/campaign update:** actual-L1 wire48873578923 has two
independently accepted finite covers: seven actual SRAM returns, real routine
return before controller take, ACK->M_ADVANCE and NACK->M_IDLE. Fixed250-clock
diagnostic and controls pass. [Finite scope](reports/PHASE4_I2C_NATIVE_CONTROLLER_FINITE.md).
Induction ERROR478s invents write-direction read-routine history; added asserted
actual write-prefix/M_PTR state. Extended window48874501168 ERROR96s loses
START history (start_age3 at read phase7); added asserted retained start_age31
from phase2 onward. No premise/oracle/RTL change. Fresh actual-native48892549926
and window48892550034 run on1d26a7b6.844 helpers pass12.96s.

Fresh coverage48868361169 is FAILED52/55: exactly three required capture inputs
absent (FileNotFoundError), no selected skips or accepted complete percentage.
Added candidate's pinned `capture_replay --fetch` before simulation; all55 tests
remain required. Fresh48892549945 runs with fixtures; old raw counters retained.
[Failure receipt](reports/phase4_fixed_coverage_attempt_48868361169.json).
Final-source100M48866091242 still queued. No new hardware/GDS change indicated
by these failures; no claim that every possible chip bug has been found.

**I2C milestone now accepted:** controller48871205442 at020d3f4b passes
unbounded induction27s, both covers70s and two actual controls101/105s.
Exact-stage recovery and independent wire/native/owner review accept actual
ACK0/NACK1 delivery within20 clocks (covers5 clocks), under its cold reduced
L1 boundary. [Accepted scope](reports/PHASE4_I2C_CONTROLLER_RESPONSE.md).
Native first-NACK48871812591 at4b6ec022 also passes independent review:
PDR16.906s/four covers16.754s/controls4.774/130.784s, actual seven reads/one FF
reply/three takes/M_IDLE return and output-independent ready admission.
[Accepted scope](reports/PHASE4_I2C_FIRST_NACK.md). Older pending entries below
are superseded by these exact source-bound acceptances.

**Next integration implemented:** new actual compiled-L1/SRAM/controller-wire
graph is cloud48873578923 at7c58fcb4. No supplied memory output/take remains;
all earlier wire/data assertions retained, actual native ACK->M_ADVANCE and
NACK->M_IDLE endpoints required. Original cut's no-later-reply invariant ends
at controller take, allowing real native ACK EXEC afterward; no input premise
added. Two graph/oracle-preservation tests and Yosys frontend pass. Separate
controller-window source now asserts exact CTRL/read spacing, no intervening
inputs,48 service clocks and actual release on the extended response schedule.
This will connect readiness lemmas through checked interfaces, rather than
matching timing numbers alone. New tests/frontend valid;833 helpers pass13.01s.
Both integration obligations need real cloud results/review; no whole-L5b claim.

**Latest I2C:** native first-NACK48869622598 at a7f1e719 passes PDR18.069s,
four covers17.064s and actual controls5.781s/147.052s. Independent review is
blocked because cover optimization omitted three actual native observations;
no component acceptance yet. Added keep attributes only, with unchanged
assertions/input schedules/native logic, and prepared independent reviewer with
14 refusal/admission tests. Fresh48871812591 at4b6ec022 is queued;830 helper
tests pass22.32s. [Preserved solver result](reports/phase4_i2c_first_nack_attempt_48869622598.json).
Controller48869010860 induction ERROR135s starts done/controller_done1 at
matching address161 but phase2/ACK unfinished. Added asserted static native-port
configuration and done/read endpoint phase history. No assumptions/oracle/RTL
change. Fresh48871205442 at020d3f4b queued. [Failed trace](reports/phase4_i2c_controller_induction_48869010860.json).

**Native first-NACK component now prepared:** cloud48869622598 at a7f1e719
is queued. Actual compiled cold L1 gets CTRL/read/first NACK with arbitrary
publication gaps/unavailable heads and monotone release. Checks seven reads,
one FF reply, NACK return to idle with no extra memory/reply, and ready NACK
admission independent of output release; four busy/late and held/released covers
plus two actual fault controls required. Harness elaboration and workflow shell
checks pass; no solver acceptance or whole wire composition yet.

**Qualification preflight corrected:** `phase4_gate_inputs.py` now selects
receipts from the fully verified accepted manifest rather than hard-coded old
47246278170/alias filenames. Tested on accepted8d2a95c3 reference, selecting
48423713607/48448054962; current RX worktree still correctly rejected as changed
physical input.816 helpers pass13.50s. Strict manifest is not advanced until the
remaining showcase suite passes, and a combined-source adopted checkout is used.

**Newest controller correction prepared:**48867733247 induction ERROR143s starts
nonmatching address1/done1/phase8 with first reply/cache history set. Added
asserted want/read publication and global phase>=7 read/ACK-finished relation.
All original assertions remain; no assumption or RTL change.814 helpers pass
13.55s. [Failed trace receipt](reports/phase4_i2c_controller_induction_48867733247.json).
Fresh corrected source will require all stages before acceptance. Earlier run
statuses below remain historical. Corrected coverage48868361169 is now running.
Protocol debug/serial/pulse and showcase memory/captures/metamorphic/peer shards
pass; final frames/personality shards remain running. No aggregate replay pass
or strict-manifest update yet.

**Newest active work:** controller48867733247 atdfb0bf2c checks the reset-cleared
unused f2 pending invariant. Earlier48866140231 induction ERROR109s starts
lane_pending4 although compiled L0 never writes f2. Added asserted zero and a
compiled-image no-f2-writer check; no premise/oracle/RTL change.814 helpers pass
13.32s. [Failed trace receipt](reports/phase4_i2c_controller_induction_48866140231.json).
Fresh exact-source coverage48868361169 atca2b489a is queued, targeting routed
7c75db9e: same55 chip cases and five component inventories (60/60/7/9/1).
Earlier48867733716 failed compilation because a command-line EXTRA_ARGS overrode
the Makefile's required --timing; corrected environment assignment preserves
existing flags. No coverage accepted from failed startup. Do not repeat these
campaigns while queued/running. No local heavy process is running.

**Latest controller research:**48864925142 at e319b28a passes finite witnesses,
diagnostic and both controls. Induction ERROR exposes first_cache_consumed1
with first_reply_published0/memory_stage0/invalid producer through the read
phase: the earlier ACK checker stopped asserting those relationships before
suffix entry. Added assertions preserving first reply/producer/consumer state
through that interval; no environment assumption or hardware change. Fresh
four-stage48866140231 at ed77d8c7 is running. Failed
[source-bound receipt](reports/phase4_i2c_controller_induction_48864925142.json)
retained; no controller theorem accepted.814 helpers pass14.30s.

**Combined-source functional reuse:** all60 jobs in48824673413 pass. Downloaded
all artifacts and checked120 JSON reports/4326 source bindings against exact
7c75db9e; [inventory](reports/phase4_fixed_functional_inventory_48824673413.json).
This is not a refreshed full line/toggle denominator or completed coverage gate.
Controller48864925142 finite covers independently decode ACK0/NACK1 delivery
in5 clocks; both actual fault FAIL/VCDs verified. [Finite-only receipt](reports/phase4_i2c_controller_finite_48864925142.json).

**I2C accepted progress:** queued ACK/second read/NACK component48722024561,
[40-clock native service deadline](reports/PHASE4_I2C_CACHE_DEADLINE.md)
48726954985, and
[actual wire/fabric service-window premises](reports/PHASE4_I2C_WIRE_MEMORY_WINDOW.md)
48824481316 all pass independent review under their explicit premises.
The last proves actual CTRL3009/DATA1 delivery, no later input before first-byte
completion, monotone actual release and48 observer service clocks. Its decoded
native FF-byte/owner cover has81 actual direction-to-done clocks. Original
oracles are retained; history/progress relations are assertions. Earlier
wire-window ERROR48726955009 and full-native PDR timeout remain unaccepted.
Matching40 and48 is not composition: native-L1 interface refinement, later
wire controller traffic, writes/recovery/warm transactions and compiler-report
comparison remain. Both aggregate compiler-composition flags remain false.

**New accepted native/wire composition:**
[48830431663](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48830431663)
at `b27916a0` passes broader native refinement and wire-premise safety, all
covers and actual controls. Independent source/log/witness and24-port cut
mapping review connects actual compiled L1/config/initial SRAM/one-clock
returns/grant phase/heads/release to the wire context. This gives a conditional
compositional cold START/address/ACK/first FF byte with actual L1 and owner
feedback. It is not the timed-out monolithic proof or whole I2C. Read
[precise scope](reports/PHASE4_I2C_COLD_INTERFACE.md). Whole compiler flags stay
false. Next main proof target: actual controller ACK/NACK wire delivery, then
queued responses/warm/repeated/write/recovery composition.

**Native write/page wrap accepted:**
[48831390997](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48831390997)
at `85d246f3` passes and is independently reviewed. Exact completed safety/
cover/store-offset checkpoints from48826202694 were verified and recovered;
the missing page-mask control now yields real FAIL/VCD9.487s with only its
negative fixture narrowed. Symbolic safety/covers are unchanged. Actual takes,
one SRAM write, busy-time queue and pointer6->7 /7->0 byte/cache/return endpoints
are decoded. Read [scope and provenance](reports/PHASE4_I2C_WRITE_BYTE.md).
This is supplied-token, single-write/initial-memory evidence, not wire writes
or STOP/recovery. The earlier timeout stays preserved as unaccepted.

**Controller response continuation:** run48834323721 at5f6b9f0e timed out
in ABC PDR at1800.032s, before covers/controls. No completed safety result or
reset-reachable counterexample is accepted; partial output progress is not
aggregate proof. [Preserved source-bound attempt](reports/phase4_i2c_controller_attempt_48834323721.json).
The next revision adds asserted native history after first-byte completion:
RX frame/producer and synchronized pad history, L0 pipeline/action/token/state,
static fabric/guard state and clock-to-delivery milestones. Observation-only
ports are reversible and native functional text is unchanged. No assumption
is added, and all old output/data assertions remain. Four independent cloud
stages check reachability, fixed-schedule250-clock diagnostic BMC, unbounded
32-step induction and real fault controls. Only complete unbounded induction,
both decoded covers and real controls can assemble into accepted evidence.
`--assemble` only recovers exact matching checkpoints and stage source manifests;
it never starts a solver or treats diagnostic BMC as unbounded proof.
The independent controller decoder remains prepared;799 helpers pass.
This is still unaccepted controller research. Later native-L1 readiness/
queued response/warm/write/recovery integration remains open.

**Current controller stage evidence:** cloud48846256656 at08989692 passes
both witness covers76.636s and the fixed-schedule250-clock diagnostic134.906s.
Independent decoding verifies controller ACK0/NACK1 reach memory in5 clocks.
However, induction reports ERROR on an unreachable nonmatching-address history
(done1 but RUN1, phase12/age52/lane state12), plus converter error; the first
fault search timed out900.032s. The second fault was not run. No unbounded
acceptance. [Finite receipt](reports/phase4_i2c_controller_witness_48846256656.json),
[failed induction/control receipt](reports/phase4_i2c_controller_induction_48846256656.json).

Corrected the bench continuation scope: done non-read branches halt as in the
parent proof, matching reads continue, and global phase/age plus idle guard
bounds are asserted. Positive safety stays symbolic; only fault fixtures fix
matching A1. This is a verification harness correction, not a chip/spec change.
All original assertions and the20-clock requirement remain. New cloud stages
will recheck the changed context; no previous stage is relabelled.

**Native readiness accepted:** [48847991491](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48847991491)
at12264211 passes unbounded PDR43.753s, four covers130.399s and both actual
fault controls. Independent review checks actual SRAM/token/reply/state history
and distinct busy-queued/idle-ready scenarios. Read
[the accepted scope](reports/PHASE4_I2C_READ_READY.md). This does not prove wire
controller timing or whole I2C. Both aggregate flags remain false.

**Latest controller correction:**48849839635 at6cb88558 passes witness,
diagnostic and both controls, but induction remains ERROR. Its invented initial
history marks controller RX/L0/output events seen before first-byte completion.
Added assertions proving these observers untouched before suffix entry; no
assumption or hardware change. Fresh four-stage cloud run48864925142 at e319b28a
is running. Redundant manual48864984777 was cancelled. No induction accepted.

**Earlier native readiness preparation (superseded by acceptance above):**
`scripts/formal_i2c_read_ready.py` retains all queued-read safety oracles and
busy-queued covers while broadening unavailable heads. It asserts that the
first native cache-return state persists with no SRAM activity until ACK is
consumed, and that an ACK is taken immediately after return when reply output
is free. Two additional covers require actual idle-ready wait and late ACK,
with both final output-release choices. This closes a needed contract only if
its unbounded proof/controls/independent review pass; no result accepted yet.
Preparation/Yosys reports zero problems;801 helper tests pass. No hardware,
physical configuration or official workflow job changes.

**Combined-source verification:** channels job in formal48824673504 passes,
including fresh adopted-source BITSYNC unbounded safety1.167s, covers11.994s
and actual original-decision/bad-reset FAIL/VCD7.982/7.779s. Downloaded snapshots,
logs/status/VCDs and native functional text were checked against that branch;
[receipt](reports/phase4_bs_flag_resolution_adopted_cloud.json).
Cold-I2C jobs reject older source-bound BS prerequisites (actual failed log
identifies src/trw_pin_bs.v); genuine refresh is required. No aggregate green
claim. Root helpers **801 pass**; repo-audit correctly rejects unqualified RX.
Historical coverage/100M receipts keep their old source scope and need final
fixed-source evidence. No new gate ticked: Phase4 remains **3/9**.

No local solver, simulation or physical campaign remains running. The existing
unexplained `tt` symlink is untouched. Raw artifacts stay ignored. Next: inspect
cloud write/GDS results, connect native L1 to the accepted interface premises,
then refresh affected final-source checks and coverage without relabelling old
receipts. The older sections below are historical where these results supersede
them.

## Active RX-fix candidate (read before the qualified baseline below)

Work is on `fix/rx-phase-reset-current`, branched from published main
`8d2a95c3`. The confirmed P8/P38 RX event/sample phase-reset bug was still
present on main; the published candidate fixes it by persisting `fph_b` in the sample
branch. The default pin regression now includes twelve length/order cases.
All 72 native test functions pass on each full/lean Icarus/Verilator build;
reverting only the assignment causes twelve actual assertion failures.
Current-source RX producer safety/covers/five controls and framing PDR/both
order covers/two controls pass. See
[the scoped acceptance report](reports/PHASE4_RX_EVENT_PHASE_RESET.md).

The fixed RTL is **not physically qualified**. Official 48423713607 below is
the unfixed baseline. Preserve the strict physical manifest: repo-audit must
reject the changed RX until fresh official GDS, extracted timing and exact
netlist replays pass. Physical jobs run in cloud CI, not locally. No Phase 4
exit gate has been newly ticked; 3/9 remains the documented checklist count,
and source-bound evidence must be checked again for the fixed revision.

Main CI at `8d2a95c3`: formal 48709872398, phase4-functional 48709872435,
test 48709872322, docs 48709872459 and lint 48709872416 pass. Unit
48709872457 was still running at the latest check. Repo-audit 48709872349
passed its physical/repository check but failed a helper test because the
lean-state proof receipt still hashed the earlier TX. A genuine current-TX
proof rerun now passes safety, both covers and all three fault controls; its
receipt is refreshed. This is separate from the expected RX qualification gap.

Affected I2C cold-composition proofs have been refreshed in dependency order;
unchanged prefix, event-projection and cache premises retain matching source
hashes. Full I2C composition and coverage closure remain open. Historical
coverage counts below must not be relabelled as fixed-RX coverage.

The published verification checkpoint is `9be3f8cf`; physical source remains
`62bd4bf4`. Cloud official GDS
[48714772345](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48714772345)
is building; do not launch a duplicate. Its strict repo-audit rejects the
changed RX as expected. Helper tests are now separated into an independent
job with immutable positive qualification fixtures; 715 passed at the published
checkpoint, and 733 pass with the followup reviewer/deadline preparation tests.
The audit itself is unchanged. Twelve fractional CLK capacity/backpressure
cases pass on current full/lean sources and both simulators; see
`reports/phase4_clock_boundaries.json`. No historical toggle union is updated.

**Additional freeze blocker recovered from older branches:** the P27
maximum-run BITSYNC flag regression fails STUFF_N=15 in both orders on
current sources (7/14 pass). Its isolated `!f6` stuffing-decision fix passes
78 full-unit test functions on each simulator plus unbounded pending-decision
safety, both covers and two real fault controls. It is staged only, not
adopted in `src/`, and needs affected checks/physical qualification separately
from the RX-only run. Read
[the candidate report](reports/PHASE4_BS_FLAG_CANDIDATE_CURRENT.md).

New I2C progress beyond receipt refresh: the actual compiled L1 now passes
unbounded first-cache-advance safety, both completion covers and two actual
fault controls. Independent cover review verifies all seven SRAM returns and
pointer=1/cache=FF/M_WAIT/PC304. This uses cold initialization, supplied input
and release, one-clock SRAM and four-clock grant premises. Read
[the new theorem and limits](reports/PHASE4_I2C_ADVANCE_READ.md).
It is not a wire-to-memory composition or later-transaction proof; both
compiler-composition flags remain false.

Cloud artifact reuse is validated, not inferred: the passing `phase4` job in
formal run 48714772513 supplies current-RX native wire/ACK-RX, SPI, UART and
reaction/isolation evidence. Relevant source hashes and retained
logs/status/VCD hashes were checked. Fresh `tripc` reports exactly match all
three SPI program variants. See
`reports/phase4_program_proof_refresh_48714772513.json`,
`reports/phase4_uart_accepted_rx_current.json` and
`reports/phase4_reaction_isolation_acceptance_rx_current.json`.
The formal workflow overall is red because its six cold-I2C jobs rejected
older source-bound parent receipts; actual failed logs were inspected.
The local cold chain has refreshed first-address, command, read-command,
ACK-release, complete read-byte and pad-owner safety/covers/all controls.
Read-byte/owner reviews and the actual-L1 finite wire witness also pass; see
`reports/phase4_i2c_rx_fix_refresh.json`. A local wire-RX rerun hit
the old 180-second runtime budget and is excluded; current cloud proof results
are used instead. No theorem or timing oracle was weakened.

The compiler audit now records the independently reviewed native L1 advance
component, while retaining both aggregate composition flags false. It accepts
`--component-root build/cloud-rx-phase4-48714772513` to review these downloaded
prerequisites without overwriting older local artifacts. Raw download is ignored.
New fractional-clock CI jobs retain raw Verilator counters for later review;
their functional passes do not revise historical denominators. A fresh 100M
campaign should target the final intended fixed source, after the separate
BITSYNC fix, rather than be repeated for every intermediate candidate.

## December 11 I2C continuation status

The complete actual-L1 wire-read PDR attempt48720827534 timed out at1800.032s;
no proof or counterexample is accepted. Exact source/log/native-snapshot hashes
are recorded in `reports/phase4_i2c_native_read_pdr_48720827534.json`. Do not
repeat the same large experiment blindly. The accepted queued-read component
48722024561 remains valid under its own stated premises.

Deadline job48724479693 printed solver PASS/control failures, but a copied
artifact-upload path lost its raw evidence. It is **not accepted**. The deadline
workflow now uploads its actual output directory and errors on missing files;
a justified rerun will recover a reviewable proof package. The cross-file
artifact regression catches both this error and the same mistake in the new
wire-window workflow before its publication. Read the December11 BUGS entry.

The next smaller composition obligation is in
`scripts/formal_i2c_wire_memory_window.py`: retain the native wire/L0/fabric/
guard/owners graph and existing cold-L1 reduction, assert actual CTRL3009/DATA1
input delivery, no additional L1 input before first-read completion, monotone
actual producer release and a48-clock observer service window. No new
assumption is added. Covers retain actual memory-head values through their
observer predicates; old cover memory-head bits were optimized away and were
not treated as payload evidence. The new window proof remains unaccepted.
It must eventually connect to the native return deadline and a checked boundary
refinement; comparing48 and40 alone does not complete composition. Both
aggregate compiler flags remain false.

## Active I2C integration research

The next independent proof obligation connects the actual compiled L1 to the
first wire-read endpoint. `scripts/formal_i2c_native_read_pdr.py` retains the
entire existing native graph and original assertions, adds pointer/cache/routine
return requirements at completed first read, and changes only ROM lowering and
the solver backend otherwise. It makes no RTL/configuration changes. The new
cloud workflow `i2c-composition-research` triggers only on this candidate branch
when its script/workflow changes, with a 1,800-second PDR resource budget.
This is unbounded safety research, not a 1,800-clock property or accepted L5b.
Even a safety PASS needs complete covers/controls and independent review.
Failure/ERROR/timeout remains unaccepted and retains exact input snapshots/logs.

This work does not depend on GDS completing. Later controller ACK/NACK,
subsequent/queued responses, writes/recovery and compiler timing composition
remain separate obligations. UART/SPI have scoped accepted results; the I2C
integration gate is still substantial work, with no reliable completion date.
Plan for multiple focused workdays, not a few remaining solver hours.

The native queued-read component is now accepted under its stated premises:
cloud [48722024561](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48722024561)
passes safety, both covers and bad-return/increment controls. Independent review
checks two actual FF replies, fourteen one-clock SRAM returns, ACK held during
routine activity, and NACK return to M_IDLE with pointer2/cacheFF/PC304.
Read [the result and limits](reports/PHASE4_I2C_READ_FOLLOWUP.md).
This is a supplied-token/read-only-memory component, not wire ACK delivery or
whole I2C. The new checker has fifteen negative/positive format/semantic tests.

A separate `i2c-cache-deadline` cloud attempt now asks for actual native return
within forty observed clocks of each consumed read request. It retains every
underlying queued-read assertion/assumption and adds a saturating progress timer;
a new request cannot erase an unfinished old obligation. Covers require both
returns and queued ACK. Too-short-budget and starved-grant controls must fail.
The native followup covers measured31/32 clocks; those finite measurements do
not establish this bound. Preparation checks pass; no deadline theorem is yet
accepted. This targets the service-time premise while full wire/L1 PDR runs.

## Current physical checkpoint (latest)

Official GDS run [48423713607](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48423713607)
completed successfully on `main` at `63ccf2af`. Its GDS, precheck,
gate-level test, and viewer jobs passed. The exact report is
[PHASE4_OFFICIAL_GDS_48423713607.md](reports/PHASE4_OFFICIAL_GDS_48423713607.md).
The official artifact contains the pushed BITSYNC candidate and the earlier
D-211 TX candidate. Final setup/hold violation counts, detailed-route DRC,
antenna, slew, capacitance, fanout, power-grid, KLayout DRC and LVS counts are
all zero. Fast/typical/slow hold slack is +0.160344/+0.367798/+0.753568 ns.

Stock setup WNS remains 0 ns because the worst setup path is a met
register-to-latch path at exactly zero. The read-only extracted audit passed on
this exact official artifact in run [48448285080](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48448285080).
It reproduces official metrics and finds +0.827814 ns worst slow functional
setup reserve (+11.991773 ns fast, +7.881153 ns typical), reporting 2,435
flop-data endpoints and 24 outputs per corner. Its source/input hashes bind to
run 48423713607. Read-only protocol replay [48448050845](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48448050845)
and Phase 3 showcase replay [48448054962](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48448054962)
are now both green on this exact official netlist: 22/22 and 28/28 cases,
respectively, with zero failures or selected skips. These are gate-level
functional replays without SDF. The strict integrated-candidate manifest has
now been refreshed locally with source-bound official, timing and replay
receipts; the local repository audit passes. A new remote CI run is still
needed to confirm repo-audit on the published revision. Keep its guard intact.
The D-185 Magic-DRC exception and 47 SRAM `DRT-0418` pin-grid
warnings remain documented; official KLayout, LVS and power-grid checks pass.
The timing audit and evidence writer were published in `0be62247` and
`87cf9ec3`; no RTL or physical inputs changed in those commits.

## Current Phase 4 status

The Phase 4 exit checklist is **3/9 complete**. Item-by-item status:

| # | Exit item | Status | Evidence / remaining work |
|---|---|---|---|
| 1 | CAN deferral decision | **Done** | D-197; expanded CAN is deferred. |
| 2 | Program-specific L5b: I2C, UART RX, SPI target; match `tripc` | **Open** | SPI sample/program/transaction proofs pass under their stated premises. UART RX is accepted by the current formal workflow under its documented receive-only/host-drain premises, including the full-chip 256-payload wire witness. I2C remains the long pole: component jobs pass, but its compiler-to-wire composition audit explicitly remains incomplete; details below. |
| 3 | Functional covergroups at target; Verilator line ≥95%, gaps explained | **Open** | Several lane/pin/host/SRAM and protocol matrices are closed, and component line evidence is strong, but the combined covergroup/toggle inventory is not closed. The required all-target report is still outstanding. |
| 4 | L2 lockstep ≥10^8 clocks, zero divergence | **Done** | Run 47367321046 and source-bound receipt `phase4_lockstep_100m.json`. |
| 5 | F-SCHED-3 and F-ISO-1 under D-199/D-200 | **Done** | Formal run 47422478258 and reviewed receipt `phase4_reaction_isolation_acceptance.json`. |
| 6 | Freeze revision has test/docs/gds jobs/lint/unit/formal green and Basys 3 build green | **Open** | No freeze revision selected. Current-RX component proofs pass; overall formal needs a fresh run with the repaired parent receipts, and strict repo-audit remains blocked on physical qualification. The Basys 3 build remains outstanding on the eventual freeze revision. |
| 7 | Official GDS on freeze revision within 6 h; record AREA | **Open** | Earlier exact candidate GDS is green, but it is not the freeze revision. Must rerun official `gds` after selecting the freeze commit and record area/runtime. |
| 8 | Push `freeze-rtl` tag and attach GDS artifacts to release | **Open** | Depends on the freeze GDS and release package. |
| 9 | GitHub Pages shows the frozen design | **Open** | Depends on selecting and publishing the frozen revision. |

Historical publication checkpoint `5e1bc34a` had no active runs at that
check; current source/CI status is in the candidate section above. On that revision, formal 48462937586, lint 48462937610, test
48462937606, phase4-functional 48462937559, unit 48462937566 and docs
48462937499 passed. Repo-audit 48462937555 failed only because the active
physical manifest still hashed the older `src/trw_pin_bs.v`. The local manifest
and its test fixture are now updated from exact official GDS 48423713607,
timing 48448285080 and replay runs 48448050845/48448054962. Local `repo_audit.py`
and the focused qualification tests pass; the remote repo-audit result remains
pending publication and a fresh run. The extracted timing audit and exact-GDS
protocol/showcase replays remain green on their source-bound official artifact;
this manifest-only update does not require hardening.

#### L5b protocol detail (do not infer gate closure from component passes)

- **SPI:** the sampled-bit, one-word, two-word, and repeated-transaction formal jobs pass in current formal run 48462937586. Their input hashes are current, and they pass under their stated readiness, sample-timing, spacing, and complete-byte transaction premises. Their embedded `tripc` reports exactly match fresh compiler output for all three program variants; see [the reconciliation report](reports/PHASE4_TRIPC_RECONCILIATION_48462937586.md). They establish the stated SPI subproperties under those premises but do **not** close the aggregate L5b checklist item by themselves.
- **UART RX:** The current formal run’s `phase4-uart-accepted.json` sets `uart_l5b_accepted: true`: native no-overrun safety plus a full-chip finite 256-payload wire witness. This is scoped to the documented receive-only and host-drain premises; it is not a claim for arbitrary host stalls, echo or every UART mode. Fresh `tripc` still classifies general L0 service as unbounded/unclassified; this is consistent with, and not overridden by, the conditional proof. Details are in [the reconciliation report](reports/PHASE4_TRIPC_RECONCILIATION_48462937586.md). The prior stale receipt has been superseded by run 48462937586.
- **I2C:** this is not one proof away. Current-source component proofs cover cold prefix/memory, first address, first command, read command, ACK release, first cached read byte, and first read-byte pad ownership, each with the listed positive properties/covers and deliberate fault controls. A finite native-L1 fixed-schedule read witness now passes after rebinding its source receipts; it checks the actual compiled SRAM read sequence, one-clock returns and pointer/cache/routine endpoint. Run 48462937586 now passes the I2C ACK-hold/window, native wire RX/ACK-RX, guard, prefix, first-address, first-command, first-read-command, first-read-byte and four-unit pad-owner component jobs. However, its compiler-premise audit explicitly reports `phase4_gate_complete: false`: the shipped command needs 9 clocks of availability while the original proved window covers only 8; a wider 9-clock window is covered, but its entry premises are not proven. It also reports `native_wire_rx_composed: false` and `later_transaction_memory_composed: false`. Therefore the missing work is to prove the real compiled lane/fabric/guard/memory path meets the required window at both profiles and to extend the composition across later response/ACK-NACK and recovery cases. Current cold first-byte proofs end before the controller's ACK/NACK and do not prove those later cases. No whole-I2C formal pass is claimed.

## Prior official failure (superseded by current physical checkpoint)

Official run [48388995179](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48388995179)
used D-211 at `d59d5154` with the stock official workflow and frozen physical
configuration. It failed slow setup at **−0.789486 ns with four paths**. This is
0.644368 ns better than official run 48120028489 (−1.433854 ns/eight paths),
but it is not a green GDS. Fast hold is +0.121378 ns; routing DRC, antenna,
KLayout DRC, LVS, slew and capacitance checks pass with zero reported
violations. Precheck, gate-level tests and viewer were skipped after hardening
failed.

The four remaining worst paths start at U0 pin-config period bit 8 and end at
fabric consumers c2, c1, c8 and c3 `last_seq`. The seven U2 cursor paths
targeted by D-211 are no longer the reported worst paths. The final max report
traces the shared path through BITSYNC resync and corrected boundary logic,
SYNC-start status event, producer load and tap-port update. A
semantics-preserving boundary-predicate rewrite is now in `src/trw_pin_bs.v`;
the SAT miter proved equivalence for every timer/input value, and BITSYNC tests
pass on Icarus and Verilator. Generic Yosys depth fell five levels to `bnd` and
two levels to `rx_load`, at +8 generic cells. UART/SPI/I2C protocol replay also
passed with the broken local sigrok decoder disabled. This candidate remains
physically unqualified. Keep legal live pin reconfiguration timed. Do not
change the SDC or physical config.

SRAM: LVS, KLayout DRC and the reported power-grid checks pass, so this run has
no SRAM signoff failure. Detailed routing nevertheless logs 47 `DRT-0418`
warnings for macro terminals without pins on the routing grid. I compared the
47 names with successful official run 47200778860: the inventories are
identical, so these are recurring macro pin-access warnings rather than a new
SRAM regression. Magic DRC is intentionally skipped under D-185, so zero raw
Magic markers are not claimed.
Full results and caveats: [official GDS evidence](reports/PHASE4_OFFICIAL_GDS_48388995179.md).

The only hardware edit since that failed run is the BITSYNC boundary-predicate
candidate. It has focused functional and SAT evidence, but no physical evidence.
Main has a `nightly` workflow in progress (run 48419685107); the latest official
GDS result is the completed failure above. The next qualification is an
unchanged official GDS run on this exact candidate revision. Do not describe it
as timing-improved until final routed setup is positive and all previous
hold/electrical/physical checks pass.

Historical publication checkpoint: RTL commit `aaeaeaf7` and docs commit
`63ccf2af` are on `origin/main`. The GDS run referenced there has now completed
successfully; see the current physical checkpoint above. Repo-audit had failed
because its active qualification manifest still bound the earlier `trw_pin_bs`
and `trw_pin_tx` source hashes. Keep that guard strict until exact-run
functional-timing and routed-replay receipts have been reviewed and recorded.

## December 9 candidate update

The one-file D-211 candidate is now present locally in `src/trw_pin_tx.v`:
`late` is derived from the signed cursor/delay relation rather than the widened
subtractor's sign bit. Cursor update, underflow detection, cycle timing,
physical configuration and official workflows are unchanged. It targets seven
U2 cursor endpoints from official GDS failure 48120028489. Local arithmetic
formal, lean/full pin-TX (19/19 each) and Verilator lint pass. The main test/lint/
formal/unit/docs/repo-audit CI at 3af4d7e1 passed before this edit; no CI or
physical run has tested D-211 yet.

To qualify it, publish the source and these docs/evidence on a new revision and
run the unchanged official `gds` workflow on that exact revision. Require GDS,
precheck, gate-level tests and viewer plus all Phase 4 timing/electrical/route
gates; do not use the failed margin screens as qualification. Repository policy
requires the user to perform Git history changes. Current local top-port Icarus
max-rate failures reproduce on baseline RTL, while the official test job was
green at the pre-candidate revision; rerun CI on the candidate before treating
functional coverage as current.

## December 9 physical follow-up

Latest main checkpoint is `3af4d7e1`; no workflow is currently running. Official
GDS run [48120028489](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48120028489)
is the current physical failure: slow setup WNS −1.433854 ns/eight paths, while
hold and required electrical/antenna/route/KLayout/LVS counts pass. The auxiliary
margin screens 48224326873 and 48358808653 did not reach post-repair STA; the
latter was killed by its 75-minute timeout. Do not repeat setup-margin screens.
Future physical qualification should run the unchanged official GDS workflow
on the exact source revision; no official workflow or frozen physical config
was modified.

An equivalent direct-comparison replacement for the TX `late` predicate was
evaluated transiently against the seven U2 cursor paths. Formal cursor
arithmetic, lean/full pin-TX tests (19/19 each) and whole-design Verilator lint
passed. The RTL file now matches `HEAD`; the candidate is not retained or
physically qualified. Local top-port Icarus smoke tests fail at maximum-rate
UART/SPI/I2C cases, but the same failures reproduce from baseline `HEAD`'s TX
RTL; no new pass is claimed. Any renewed RTL candidate needs an unchanged
official GDS run on its exact revision before timing can be claimed. User must
run Git history operations under repository policy.


## December 8 rc1 physical experiment publication

The approved auxiliary workflow/helper/tests and D-210 failure evidence are
being published on main. Main hardware/config and the official workflows stay
unchanged. The trial pins existing combined hardware f4d7aba3, action715292c3,
support-tools1ab70c74 and LibreLane3.1.0rc1, changing only GRT setup repair
margin0→2ns inside isolated CI. A native action pass and the additional strict
read-only audit are required; it is not an official freeze/precheck pass.

Official48120028489 failed at slow setup (−1.433854ns/eight paths), despite
passing hold and required physical error counts. The current toolchain differs
from the older passing dev8 diagnostic. See
reports/PHASE4_OFFICIAL_RC1_REGRESSION.md. The remaining combined-source logical
proof/coverage edits are local in /tmp/tripwire-bs-sram-closure, not published
by this small workflow commit group. Continue that work on its existing branch;
do not claim complete I2C, coverage or freeze from this experiment.


Phase 4 is in progress: **3/9 exit items are complete**. Start with this file,
the latest WORKLOG entry and `docs/design/phases/PHASE4_STRETCH_AND_FREEZE.md`.

## December 7 continuation

**New confirmed blocker:** qualified ordinary RX has an EV_RESET/concurrent-sample
two-phase-position bug. See [BUGS](BUGS.md) and the [isolated candidate patch](reports/patches/rx_event_phase_reset.patch).
The synchronized-pin reproducer misses the next DATA word on qualified RTL.
The candidate passes full/lean Icarus and native unbounded framing-bound proof
plus covers/controls; wider regression/Verilator are in progress. Qualified
`src/` remains unchanged. Default I2C's stable-B event qualification excludes
this specific coincidence, but the general primitive must be fixed before
freeze; a hardware fix needs fresh affected verification and qualification.

Latest continuation: [wide native BITSYNC frames](reports/PHASE4_BS_WIDE_COVERAGE.md)
pass all sixteen native cases, adding 118 full-pin directions. Full unresolved
count is now **228**; lean171/chip1446 and completed lane review remain separate.
Our separate functional workflow now includes 56 native jobs. Actual-L1 ROM
lowering must elaborate deferred modules before `proc -norom`; its corrected
research task runs under `build/formal_i2c_native_read_logic/`. No new unbounded
acceptance follows from the earlier failed lowering attempt.

Latest accepted coverage milestone: the [native lane baseline review](reports/PHASE4_LANE_SLOT_COVERAGE.md)
is complete: 672 of 677 original zeros exercised, five source/fixture explanations,
**zero unresolved lane directions**, original 4,670-point inventory retained.
Both native simulators pass all-slot field/condition, SRAM/routine, preemption,
GETK/LDIH and reset checks. Our separate functional workflow now has 54 jobs.
[Wide timed SHIFT prefix/restart](reports/PHASE4_LONG_PERIOD_COVERAGE.md) adds four
full and 78 lean observations. Full/lean/chip remainders are **346/171/1,446**. The overall coverage gate stays open.

A [finite native-L1 cold-read witness](reports/PHASE4_I2C_NATIVE_READ_WITNESS.md)
now passes complete decoded FF-byte/owner/SRAM checks with actual compiled L1.
Its advance_read routine reads the next cache byte and returns (pointer 1/cache FF).
It is finite evidence, not a replacement unbounded theorem. The separate formal
workflow reproduces it; there are now six cold-I2C matrix jobs.

Actual-L1 research: `scripts/formal_i2c_native_read.py` replaces the cold-interface
reduction with the compiled native memory lane and exact one-clock SRAM ROM reads.
It is a diagnostic, with no accepted theorem receipt or required CI task. Base
checks alone do not establish unbounded safety. Review its current raw status
under `build/formal_i2c_native_read/` before any rerun. The first three attempts
ended ERROR after induction failures and witness-export sort errors. A separate
`formal_i2c_native_read_logic.py` variant under `build/formal_i2c_native_read_logic/`
tests literal-ROM combinational lowering; check its current status before acting. Existing accepted parent
receipts remain unchanged and retain their stated cold-L1 reduction.

**699 helper/model tests pass** against the restored, 521-blob-verified historical fixture.

The [cold first read-byte proof](reports/PHASE4_I2C_FIRST_READ_BYTE.md) now passes
unbounded safety, three independently decoded native covers and three actual
fault controls. It reaches the initial cached FF byte and tail release before
controller ACK/NACK. The [native four-unit pad-owner extension](reports/PHASE4_I2C_READ_PAD_OWNERS.md)
also passes safety, completed decoded read cover and actual stolen-owner FAIL/VCD.
SDA and guard feedback now traverse the real mux for this cold prefix; the proved
cold-L1 reduction remains explicit. Later bytes/SRAM/queued/warm/repeated/recovery
remain open; both full compiler-composition flags remain false.

[All nine tap counters](reports/PHASE4_CHIP_TAP_SATURATION.md) saturate, clear and
refill correctly on both simulators. The exact chip coverage union adds 550
original zero directions: 1,565 now observed, 695 source explanations and 94
separate proof explanations, leaving **1,446 unreviewed** of 3,800 original zeros.
Full/lean/lane unresolved counts remain **350/249/338**. Original counters stay
unchanged. Our separate functional workflow now has 48 jobs; formal includes
the new byte/owner proofs and independent decoders in five separate matrix jobs. Neither has fresh remote CI for local changes.

## December 6 checkpoint (historical counts; see current totals above)

Latest continuation: **593 helper/model tests pass**. New accepted local
[cold L1 first-reply proof](reports/PHASE4_I2C_FIRST_CACHED_REPLY.md) and
[lean disabled-state proof](reports/PHASE4_LEAN_DISABLED_STATE.md) include
unbounded PDR, covers and real fault witnesses. Three
[finite actual-L1 ACK wire witnesses](reports/PHASE4_I2C_ACK_WITNESS.md) are
independently decoded and source-bound. The new conditional
[first wire-ACK theorem](reports/PHASE4_I2C_FIRST_ACK_RELEASE.md) passes unbounded
safety, decoded covers and real controls. The original ACK drafts remain unaccepted;
`formal_i2c_first_ack.py` and `formal_i2c_first_ack_composed.py` are prototypes,
not required CI and do not create an accepted theorem receipt.

The latest [full-timer union review](reports/PHASE4_FULL_TIMER_COVERAGE.md)
leaves **350 full and 249 lean** directions unresolved. Exact old inventories
remain 7,426/4,404; full has 1,087 union observations plus 36 source explanations,
lean has 357 union observations plus 695 source and 94 proof explanations.
Chip remains separate: the [direct lane-store union](reports/PHASE4_CHIP_LANE_CONFIG_COVERAGE.md)
observes 1,015 original zero directions across pin/lane store runs. Of 2,785
still-zero native-group directions, 94 have separate proof explanations and
695 have checked [lean constant explanations](reports/PHASE4_CHIP_LEAN_CONSTANT_REVIEW.md),
leaving 1,996 unreviewed. Each wildcard record is counted once, without
per-instance inference. Lane now has 338 unresolved. No wildcard or per-unit inference. Separate functional CI is
now 46 jobs; local workflow changes need publication and fresh CI.


Published main remains `d1bfc1632f0917551f618b09a70f345f47e62845`.
All seven push workflows and nightly **47672397838** now pass on that revision;
[checkpoint receipt](reports/phase4_checkpoint_d1bfc16.json). The repeated SPI
artifact was checked against all 57 source hashes, proof logs and six witnesses;
[CI acceptance](reports/phase4_spi_ci_acceptance_d1bfc16.json). Local additions
below are uncommitted and have no fresh remote CI. No commit/push is authorized
by the current session, and no hardware or official workflow changed.

- Restored 41 evidence files from the user's ZIP to `build/phase4-coverage/`.
  All 25 raw artifact/LCOV hashes match the committed combined receipt; only
  its documented evidence-kind annotation differs. Original source paths match
  this workspace. Archive: `build/phase4-coverage-source.zip`; restoration record:
  `build/phase4-coverage-restore.json`. Raw counters were not rewritten.
- [Lean review](reports/PHASE4_LEAN_CONSTANT_REVIEW.md): 695 of 1,395 original
  zero directions explained, 700 unresolved, all 4,404 directions preserved.
  [Lane review](reports/PHASE4_LANE_CONSTANT_REVIEW.md): 5 of 677 explained,
  672 unresolved, all 4,670 directions preserved. [Full-pin review](reports/PHASE4_FULL_PIN_CONSTANT_REVIEW.md):
  36 of 1,473 explained, 1,437 unresolved, all 7,426 directions preserved.
  These are source-bound explanations, not new hits or coverage closure.
- [EVENT timestamp projection](reports/PHASE4_I2C_EVENT_PROJECTION.md) passes
  unbounded native L0 equivalence, both polarity covers and two actual fault
  controls. Our separate formal workflow now reproduces it. Static blocking
  release is monotone until sequence changes; it is not an always-ready sink.
- [First-address integration](reports/PHASE4_I2C_FIRST_ADDRESS.md) now passes
  unbounded k-induction (16.230 s), all three covers (47.477 s), and three
  actual fault/VCD controls. All 65 source hashes, logs and witnesses were
  independently rechecked. Native START/address RX, producer release, compiled
  L0/full fabric and guard establish first ACK-command availability. The theorem
  ends before U0 consumes/transmits ACK; direct guard feedback and the proved
  CTRL-only L1 reduction remain explicit. Neither full compiler-composition
  flag nor the L5b gate is closed. Our separate formal workflow now runs it;
  local additions still need fresh CI.
- Model exploration at arbitration PERIOD=50 fails: WAIT_RISE is armed after
  the observed first SCL rise. The accepted 35-case native/qualified matrix
  remains valid at its recorded settings. Faster arbitration and the SPI flash
  maximum-rate evidence remain gaps in the wider matrix; see the corrected
  [audit](reports/PHASE4_PROTOCOL_MATRIX_AUDIT.md).
- Final helper/model regression: **593 pass**. Repository audit and whitespace
  checks pass. The exact historical test fixture was restored from Git revision
  `fc1e7a15bc669505062754cd57a57c519b94d02e`; all 521 exported blobs matched.

Next: extend the accepted conditional first wire-ACK prefix through read-byte
completion and later memory/queued/repeated transactions and recovery, rather than repeating
unchanged monolithic runs, address the listed protocol-rate gaps, and continue
chip/full/lean/lane toggle review. The accepted first-address theorem is limited to its command-visibility
endpoint; prior failed attempts and bounded diagnostics remain unaccepted.
No local solver remains running. Some
sandbox command-start requests stalled before shell execution; approved outside-
sandbox commands worked. Do not restart unchanged long lockstep or qualified GL.
Phase 4 stays **3/9**; freeze GDS/Basys, tag/release and viewer remain later.

## Additional local native evidence

[Configuration coverage](reports/PHASE4_CONFIG_COVERAGE.md) now has passing
Icarus and baseline-matching Verilator runs. Of the original full-unit zeros,
871 are newly exercised and 36 separately explained, leaving 566 unresolved.
For lean, 237 are newly exercised and 695 explained, leaving 463 unresolved.
The chip's separate native-group inventory has 462 newly exercised zeros and
3,338 still zero; wildcard groups do not establish per-unit closure. Original
raw counters and all three denominators remain unchanged. Lane review still
leaves 672 unresolved. Compact receipts bind exact source/counter/XML identities.
Our separate functional workflow adds six configuration jobs; fresh CI is pending.

[Native guard completion](reports/PHASE4_I2C_GUARD_COMPLETION.md) proves nine
pulses and idle return, with covers and two actual fault controls. The
[driver-monitor lemma](reports/PHASE4_I2C_DRIVER_MONITOR.md) independently proves
the pause-aware helper and preserves a real counterexample to the old equality.
Both are in our separate formal workflow. The accepted first-address proof
also asserts initialized ROM/constant values, native U0 TX idle state and TX
cursor bounds. These refinements let induction prove the actual prefix while
retaining native queue/release and the nine-clock ACK availability obligation.
Its receipt is `docs/reports/phase4_i2c_first_address.json`.

## Latest symbolic ACK diagnostic

The most recent `formal_i2c_first_ack_composed.py` remains unaccepted. Its
32-step base passes, while induction has failed/error or timed out. The
separate deepest-only 32-step query also exhausts 180 seconds. No result receipt
exists and no compiler-composition flag changes. A separate configurable runner
now gives this prototype a 900-second default, with explicit induction-success
checking and process-group cleanup; the shared runner and old proof receipts
are unchanged. The first longer run reached induction failure/converter ERROR
after roughly four minutes. A guard-history assertion refinement was rejected
because native tag filtering also advances the consumer sequence. The corrected
producer/token/consumer relationship and monotone cold-memory-stage assertion
were checked. The final attempt ends after 89 s with basecase PASS, induction
failure at the queued-read command deadline and witness-converter ERROR. It is
rejected; no TRIPWIRE solver remains running. See the latest WORKLOG.
Read-only native RX override/OE/timed-idle and full-interval static-fabric,
framing, driver-chronology and handshake relationships are asserted. Those
prototype refinements do not promote the accepted finite wire traces to safety.
Next: prove command delivery through actual consumption as a smaller endpoint,
then compose a native ACK/queued-eight-bit-read interface with checked premises.
Later memory/queued-response/recovery remains open. Do not restart an unchanged
monolithic search merely because the preceding retry timed out.

## Subsequent command-consumption and coverage checkpoint

[First ACK command consumption](reports/PHASE4_I2C_FIRST_COMMAND.md) now passes
unbounded k-induction, all three covers and three actual semantic fault/VCD
controls. All 72 source bindings and native cover observations were checked.
This extends visibility to actual U0 take and L0 producer release. The separate
first wire-ACK theorem now extends through setup/hold/release under its explicit
cold/static/timing/direct-guard premises; later memory remains open.

[RX SETN length checks](reports/PHASE4_RX_LENGTH_COVERAGE.md) add 20 full/20
lean observed directions beyond the prior union: 350/249 remain unresolved.
[All-slot lane payload checks](reports/PHASE4_LANE_PAYLOAD_COVERAGE.md) add
334 native lane directions, leaving 338 unresolved plus five separate source
explanations. Both have passing Icarus and matching-Verilator evidence. Original
counters and line-coverage receipt stay unchanged; no chip transfer is inferred.
593 helper/model tests pass. Current changes are local, not remotely validated.

The [queued cold-read command proof](reports/PHASE4_I2C_FIRST_READ_COMMAND.md)
now passes unbounded safety, all three covers and actual blocked/corrupted/
missing-release controls. The direct halted chip-store check passes both
simulators and adds 553 aggregate chip directions. The [first wire-ACK theorem](reports/PHASE4_I2C_FIRST_ACK_RELEASE.md) now passes
unbounded safety, all three independently decoded covers and all actual fault
controls. No TRIPWIRE solver remains running. Read-byte completion, later
SRAM/queued/repeated/warm transactions and recovery remain unproved. No compiler flag
or Phase 4 exit box is promoted. See the final WORKLOG entry for run outcomes.

## Hardware baseline

Official main GDS run **47246278170** qualifies the real design: 8×4 CMOS5L,
two lanes, four pin units, 512×16 SRAM, 20 ns clock. Reported functional slow
setup reserve is +0.359268 ns; fast hold is +0.146526905867 ns under the documented
SRAM signoff policy. RTL, physical configuration, macros, info.yaml and official
workflows are unchanged by this session. Firmware fixes do not reopen Phase 2.

Revision `d1bfc1632f0917551f618b09a70f345f47e62845` has all seven push
workflows green, including unit 47602504614, formal 47602504580 and functional
matrix 47602504522. Nightly 47672397838 also passes on this revision.
The December 6 local additions still need publication and fresh CI. Check remote state:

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
   The bounded lean review now explains 695 of 1,395 zeros from explicit masks,
   cached flags and no-BITSYNC assignments; 700 remain unresolved. Its retained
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

December12 next whole-transaction induction:48943045308 starts with invented
transaction_done1/command_count0, halting native RUN before START; basecase and
full450-clock fixed-schedule BMC pass. Added asserted terminal/STOP-marker history,
not assumptions. Complete debug graph still passes through STOP/drained idle.
Fresh cloud job required; no whole-program or physical change acceptance.


## Qualified parent checkpoint notes (historical)

December12 fixed-source coverage checkpoint: [directed review](reports/PHASE4_FIXED_DIRECTED_COVERAGE.md)
revalidates exact7c75db9e/native5.049 counters from48939293933 and host-only
48940158186. Host/lane/pad-owner component-zero reviews complete; full138,
lean48 and chip1446 remain unresolved. Source/proof explanations retain raw
counters and do not establish per-instance wildcard hits. Broader matrix still
open; Phase4 stays3/9. No RTL/config/physical delta. Full read/STOP proof research
remains on the RX-only branch; no transfer to this BS source is accepted.

Fresh coverage48892549945 independently reviewed:192/192 tests,422 candidate
source hashes and24 raw artifact hashes, pinned5.049 native LCOV matches
987/990 lines99.70%. [Source-bound review](reports/PHASE4_FIXED_COVERAGE_48892549945.md).
Fresh toggle inventory retained separately; no transfer of old directed hits
or full coverage gate acceptance. No hardware or physical setting changed.

Latest: final-hardware100M refresh48866091242 at7c75db9e is independently
accepted:20 distinct5M shards, zero divergences, actual XML/logs and identical
source/tool identities checked; current combined worktree inputs match.
[Bound receipt](reports/phase4_fixed_lockstep_100m_48866091242.json).
Do not repeat on unchanged inputs. Fresh coverage48892549945 continues.
Physical qualification remainsd14ee188/current hardware7c75db9e; no extra GDS
or RTL change. Old queue statuses below retain their date/source scope.


## Combined RX/BITSYNC physical qualification — December 11

This worktree's hardware remains7c75db9e. Official GDS48824673378 (all four
jobs), extracted timing48864969178,22-protocol48864973874 and28-showcase
48864979614 all pass on its exact netlist/source. Both replay aggregates were
independently checked against raw XML/receipts and209 showcase software hashes.
The accepted integrated physical manifest now binds these four receipts.
Strict verify_integrated_candidate and repo_audit pass; unchanged physical
settings, official workflow and D-185/D-196 signoff policy. Functional slow
setup reserve+1.104056ns; fast hold+0.129576353315ns; GDS8270s; instance AREA
1198260um² including filler. No SDF or silicon evidence.

This qualifies the combined physical candidate; it is not a freeze selection
or completion of Phase4.100M refresh48866091242 and fresh coverage48868361169
target unchanged7c75db9e. I2C research continues in the separate RX-only
`fix/rx-phase-reset-current` worktree; controller48869010860 and first-NACK
48869622598 are active. Its old-source receipts must not be relabelled after
adopting BITSYNC; a matching cold-wire prerequisite chain is still needed.
Do not merge away either worktree or launch another hardening just for docs.
Older run statuses below retain historical scope.


## Active combined-fix qualification branch

This worktree is `fix/bs-flag-current` at `/tmp/tripwire-bs-flag-current`.
The primary `/home/younix/protocol-emulator-asic` worktree remains on
`fix/rx-phase-reset-current` for source-stable I2C research; do not confuse them.
The BITSYNC flag fix is now adopted here: `s_due` excludes pending `f6`.
It is the only hardware delta from the measured RX-only setup failure.
Fresh full/lean suites pass 78/72 functions on each Icarus and OSS Verilator;
742 helper tests pass. Read [adoption evidence](reports/PHASE4_BS_FLAG_ADOPTION.md).
Own formal CI now runs the native flag safety/covers/real controls on `src/`.
Official workflow jobs, physical config, constraints and qualification manifest
are unchanged. A fresh official cloud GDS is required, not yet accepted.

Full-source proof/coverage receipts below remain scoped to their older inputs.
The changed BS file invalidates matching source-bound chains until actual
refresh; do not rewrite receipt hashes or call aggregate formal CI green.
Native L1-only deadline/followup inputs are unchanged. No gate ticked.

## Latest checked results — December 11
