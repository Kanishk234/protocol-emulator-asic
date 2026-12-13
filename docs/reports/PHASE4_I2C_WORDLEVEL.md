# Word-level SMT preparation comparison

The accepted generic-write fault artifact contains a6,782,104-byte SMT model
with460 assertions. Its native models are read into Yosys, then explicitly
techmap runs before SMT export. That turns word operators into generic bit
cells even though the SMT backend supports word operators. The fault search
took4393.063s; the positive bit-level task timed out at7200s while checking
step501/650, without a proof or counterexample. This motivates
a representation comparison, not a claim that model size caused runner loss.

The new comparison removes only that explicit techmap line. Every prepared
native/ROM/property source, assertion, assumption, fixed peer schedule,650-clock
bound, Z3 engine and completion deadline remains byte-identical. A regression
checks the full file inventory and exact one-line configuration difference.
The unchanged native wrong-store mutation is required to yield actual FAIL/VCD;
positive must yield actual bounded PASS. A missing/empty SMT assertion model
is rejected. No unsupported status is accepted.

Both cloud tasks allow7200 seconds and retain all raw configs/snapshots/logs/
VCD/status, plus SMT size/function/assertion metrics. Read-only live progress/
resource output is enabled. Native hardware/physical configuration is unchanged.
No performance improvement, semantic proof or Phase4 exit is claimed before
results and independent artifact review. This is not another unchanged run:
it changes the solver's input representation while retaining the obligations.

The independent acceptance checker is ready for both representation types.
It rejects unknown transformation recipes or incomplete source inventories,
regenerates the original generic graph, and permits only the one techmap-line
difference before recovering actual config/snapshot/log/status/VCD. Word-level
metrics must match the actual SMT file and contain nonzero assertions. The
previous bit-level control was re-reviewed with the same native425-clock
wrong-store decode. A ready checker is not an accepted word-level result.

## Actual comparison outcome

Both49060965106 tasks TIMEOUT7200s while checking assertions at step422.
The [positive timeout](phase4_wordlevel_bounded_timeout_49060965106.json) and
[control timeout](phase4_wordlevel_control_timeout_49060965106.json) independently
regenerate the exact native graph/config/snapshots and validate actual timeout
logs and SMT metrics. Models are2,290,136/2,290,514 bytes, each460 assertions.
Despite reducing the6,782,104-byte bit-level model, this did not improve solver
progress; no theorem or actual word-level control counterexample is accepted.
Do not repeat unchanged.

The next controlled comparison uses ABC SAT-based bmc3 on the original
bit-level generic obligation. Its only configuration difference is the proof
engine: source/compiled images/assertions/assumptions/schedule/depth650 and
deadline640 stay identical, checked by a full preservation regression. The
same native wrong-store mutation must produce actual FAIL/VCD. Both tasks
have7200-second cloud budgets. No performance or proof result is claimed in
advance; this does not establish unbounded/warm/full timing or L5b acceptance.

The generic-write independent reviewer now supports that exact ABC recipe,
regenerates and compares the original graph allowing only the engine-line
replacement, requires a nonempty actual AIG bad-property model and the actual
650-frame completion message for positive acceptance. Actual wrong-store
FAIL/VCD still needs the same decoded native address/data corruption. Unknown
engines/recipes and empty assertion models are rejected. The existing bit-level
fault was re-reviewed unchanged using this checker. No ABC result is accepted
merely because its checker is ready.

ABC wrong-store49071933979 reports output178/frame426 in362.33s, then pinned
aiw2yw crashes on an unmapped input and leaves partial witness JSON. Actual
SBY status ERROR/rc16 and no VCD; [source-bound error record](phase4_abc_converter_error_49071933979.json).
This is not an accepted control or a chip failure. The positive job continues.
Separate recovery uses the pinned direct AIG reader to check that preserved
constraints force native failure, then emit and decode an actual FAIL/VCD.
No vendor patch, search rerun or original ERROR relabeling; actual recovery
results and independent acceptance remain required.

## Accepted generic bounded SAT result and next warm check

The positive49071933979 task completes all650 frames in990s. Its
[independent acceptance](phase4_generic_abc_bounded_acceptance_49071933979.json)
regenerates native/compiled sources and exact engine-only configuration,
recovers real source snapshots/log/status, verifies nonempty AIG445 bad
properties and the actual650-frame completion. Actual engine log includes
frame649 completed and no output asserted in650 frames. All65536 pointer/data
pairs must complete the fixed cold-write schedule by clock640. No unbounded,
warm, arbitrary queued/recovery or full-profile L5b theorem follows.

The separate first witness recovery49073447800 stopped before solving because
the pinned legacy parser rejects ninitff1553 metadata;
[actual error receipt](phase4_abc_recovery_format_error_49073447800.json).
A checked adapter removes only that non-signal metadata line, keeps every
input/init/latch mapping byte-identical and rejects unknown records. The same
native witness-sufficiency/FAIL-VCD checks remain required; no original ERROR
is relabeled and no ABC search is repeated.

The faster SAT engine is now prepared for the unchanged1500-clock warm graph:
cold write/STOP, warm pointer restore, repeated START, actual stored-byte read,
NACK/STOP/drained idle, all65536 pairs, internal peer schedule, completion by1490.
Only the engine changes; preservation regression checks every prepared byte.
Actual warm result, wrong-readback fault evidence and independent acceptance
remain required. This is not a named-rate/unbounded/general-transaction proof.
