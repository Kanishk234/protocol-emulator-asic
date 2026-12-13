# Complete-transaction induction with native observer history

The latest plain read induction allows an impossible history: native RPC304
(prefetch already completed), but total_reads0. Long pauses outlast its finite
induction window. The complete graph's functional oracles still pass their
reset BMC/witness/control package; this induction failure is not accepted as
a proof or automatically classified as an RTL defect.

The new separate transaction-history experiment retains every native/compiled
input, original service graph, protocol assertion and assumption. It adds only
asserted invariants and changes induction depth32 to64. Two generator tests
check exact source preservation after removing the added assertion block,
unchanged assumption count, unchanged native/compiled files and task options.
The parallel PDR graph is not modified or restarted by this separate file.

## Added history

| Native context | Asserted relationship |
|---|---|
| First read prefetch | RPC299/300/301/302 imply1/2/3/4 actual requests;303 allows5 or6;304 requires7. Non-read addresses require0. |
| Later read prefetch | Corresponding positions require8–14 requests; RPC304 distinguishes the entry return from the completed second prefetch. |
| Second read wire | Raw and native sample counts follow phase/synchronizer history; retained framing/echo/ACK state follows those samples. Untouched NACK/STOP markers cannot be invented before their phases. By phase8, later prefetch must have completed with pointer2/cacheFF. |
| Pointer/write routines | Actual literal-ROM positions tie native request counts to the4-request pointer refresh and12-operation store/page-wrap/prefetch. LD/ST intervals allow both adjacent counts. |
| Write boundary/STOP | Pointer refresh is complete before the next data word; store and real STOP delivery are complete by the checked final idle prefix. |

These are obligations to prove, not assumptions constraining the hardware.
The compiled entry/routine layout is checked before applying count identities.
The original expected-byte, ACK/SDA, memory bus, delivery, error and final-state
assertions are all retained. No supplied L1 replies/takes or extra peer premise
is introduced.

Eight local native replays pass with zero assertion errors: readA1, write-address
A0 and nonmatchingA2 branches, plus complete write, each at fixed advance and
with13-clock paused advancement. Replays include eight terminal clocks. Read
finishes at409/843 clocks and write at556/900 including that tail. These are
finite debug checks, not unbounded acceptance. Raw logs stay ignored in
build/transaction-history-smoke/.

Separate cloud jobs attempt actual unbounded Z3 induction with64-step base and
induction search,40-minute solver budgets and exact raw checkpoint inputs.
A PASS requires the actual induction-success log/status; timeout/error is not
accepted. Independent review and source/functional-oracle reconciliation are
still required. This work targets complete cold read/write cases; generic,
warm/repeated/recovery and full L5b/compiler acceptance remain open.

## Z3 timeout and alternate solver

Both read/write jobs49018335133 on6ff83d07 exhausted2400 seconds. Read
basecase reached47 and induction was solving32; write induction was solving30.
The timeout receipts and saved log hashes are recorded in
[the failure record](phase4_i2c_transaction_history_timeouts_49018335133.json).
No success or real counterexample is accepted. The next run selects Bitwuzla
instead of Z3 for the same64-step induction graphs. Four preservation tests
verify the native graph, assumptions and all assertions are byte-identical;
only the proof solver line differs. Output folders identify the alternate
solver explicitly. No unchanged Z3 or PDR attempt is restarted.

At the user's request the next complete-history jobs allow7200 seconds per
solver, with140-minute job limits for setup and artifact retention. The earlier
40-minute limit was an operational budget, not a theorem requirement. Exact
solver budgets are recorded in inputs and success/timeout receipts. A longer
run still requires actual induction success; elapsed time never earns a PASS.

## Attempt2 lost runners; visible Z3 follow-up

Both two-hour Bitwuzla jobs49042048189 attempt2 failed after the hosted runners
lost communication. Check-run annotations list possible CPU/memory/network
causes, but do not establish which happened. No proof artifacts were uploaded;
job-log retrieval returns BlobNotFound. The
[source-bound operational record](phase4_history_runner_loss_attempt2_49042048189.json)
binds observed annotations. Neither a proof result nor a counterexample is
accepted. No unchanged Bitwuzla retry.

The follow-up uses Z3 on the original64-step strengthened graphs, still with
7200 seconds and140-minute jobs. The earlier Z3 run had2400 seconds and made
progress without runner loss. A read-only daemon emits proof/basecase/induction
log tails, host available memory and the largest owned descendant RSS every60
seconds. It reads no command lines and stops when the proof exits. Telemetry
adds no assumptions, assertions or solver-status acceptance rule. Original
graph preservation and operational guard tests pass. This diagnoses resource
problems and gives the known-progressing engine the larger budget.

## Actual two-hour Z3 outcome

Both49059995479 jobs TIMEOUT7200s. The exact original graph/config/snapshots,
source inventory and actual timeout receipt/log hashes regenerate in the
[read record](phase4_history_read_timeout_49059995479.json) and
[write record](phase4_history_write_timeout_49059995479.json). Read last checked
base assertions55 and tried induction23; write last checked base assertions63
and tried induction21. Neither is accepted as an unbounded theorem or real
counterexample. Do not repeat unchanged.

The final live samples have about1.2GB RSS per solver,12–14GB available host
memory and swap available. This does not establish memory exhaustion as the
cause; the jobs were explicitly stopped at their solver budgets. The combined
workflow log hash is bound in both records. A source-preserving ABC SAT BMC
comparison is prepared for the separate generic-write obligation, while
unbounded complete-transaction/history composition remains open.
