# Word-level SMT preparation comparison

The accepted generic-write fault artifact contains a6,782,104-byte SMT model
with460 assertions. Its native models are read into Yosys, then explicitly
techmap runs before SMT export. That turns word operators into generic bit
cells even though the SMT backend supports word operators. The fault search
took4393.063s; the positive bit-level proof remains in progress. This motivates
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
