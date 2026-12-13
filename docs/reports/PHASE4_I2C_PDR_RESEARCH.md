# Complete native transaction PDR research

The separate i2c-transaction-pdr workflow tries ABC PDR on the existing complete
cold read and write graphs. It changes only the safety engine from smtbmc z3
to abc pdr. Every native/compiled source, service graph, assertion, assumption,
symbolic input and task option is otherwise byte-identical to its generator.
Two regression cases check that exact identity before publication. Both graph
preparations also pass the qualified-source and direct-native input guards.
No supplied L1 response/take or additional assumptions are introduced.

Each independent cloud job has a40-minute solver budget inside a50-minute job,
using the same pinned2026-06-29 OSS CAD Suite. No local solver is launched.
The existing checkpoint helper preserves raw sources/config/status/logs and
requires the actual unbounded `Property proved.` message before PASS. Failed
or timed-out trials do not write a success result; raw evidence is retained.
A raw PASS still requires independent review and matching witness/diagnostic/
control/compiler evidence before accepting its named property.

This is an alternative reachability engine for the complete transaction work,
not an additional first-byte lemma. It does not widen scope: read is the named
cold initial-FF two-byte ACK/NACK/STOP case; write is cold A0/07/A5 with one
mutable SRAM word and page wrap. Static owners/configuration and no accepted-
transfer reset remain explicit. Generic payloads/transactions, warm/repeated
START, recovery and full L5b/compiler agreement remain open. Results pending.

The separate read induction smoke regression now explicitly installs the Ubuntu
Icarus package, as native RTL CI does. Without it the formal runner selected
OSS Icarus14, which rejects declaration-after-use in the instrumented fixture
and native copies. Local system Icarus12 passes all three address branches and
both intended negative controls. No qualified RTL or formal graph is changed
to address this frontend compatibility failure.

## Actual first trial outcome

Both jobs49010610866 on71bd43c7 exhausted2400-second budgets. Their raw timeout
receipts and matching log hashes are independently checked and recorded in
phase4_i2c_transaction_pdr_timeouts_49010610866.json. Neither is a proof or an
accepted real counterexample; partial engine progress is not gate acceptance.
No unchanged rerun is requested. The next experiment adds asserted native
request/observer history for complete-transaction induction, keeping all
original functional oracles and assumptions. See PHASE4_I2C_TRANSACTION_HISTORY.md.

## Qualified-source retry on the strengthened native graph

Run49151975581 on source revision27d8e23b attempted ABC PDR for read and write
on the complete native graphs with the newly asserted history. Both jobs
exhausted their2400-second budgets. CI logs show `TIMEOUT` from the runtime
wrapper, with no `PASS` or returned `FAIL`/counterexample; this is not evidence
of a chip defect. It is a bounded resource outcome, and no unchanged PDR retry
is planned. The longer read/write SMT induction campaign49151975600 remains
the active unbounded attempt; its results must be inspected before choosing a
new decomposition.
