# TRIPWIRE Phase 2 frozen experiment plan

Local reference c5926b241a12a2b9f9166fe78be4027dec169d9f, published
reference 2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b. Release/IRQ options
from Phase 1 are held enabled in the new factorial control, except
explicit old-interface compatibility and full stock comparisons.
The prior frozen results (96 rows, 39 exact cross-simulator pairs)
remain unmodified. No new candidate measurements precede this plan.

## Candidate contracts

A: opt-in count (48) OR elapsed observed age (2,400 modeled clocks),
maximum burst 48. A validated snapshot observes newly committed logical
sequence ranges; preserve first observation through polls, payload and
release. Threshold at call entry; expired minimum 1 permits *up to* 48
words. For known finite tail use min(count, remaining). Open stream does
not assume last word. Preserve exact defaults and fault/retry behavior.

B: generic read-only alias 0x9000–0x91ff. Address low nine bits
select normal SRAM except low two bits 3, which returns direct live
per-unit overrun[5:0], late[11:6], HOST_IN free[12] and v1 signature
[15:13]=101. Three preceding SRAM words are read through the normal
host slot in order; status at word load follows metadata. This is a
conservative sequential observation, not an atomic multiword latch.
P1 uses 0x90a0..0x90a3 for existing cursor/arm layout; no P1 firmware
or ring address change. Exclusive ownership, monotonic commit, cumulative
confirmed release and unchanged epoch make the old ordered read coherent.
Keep all fresh post-payload checks and fail closed if alias unsupported
or reply malformed; use explicit B option only. Expected saving 273 clocks
per snapshot (785 vs 1058); no assertion of equal p99 saving.
Do not alter default selectors, physical configuration, clock or SPI rate.

C: one caller-owned monotonic nonblocking scheduler. No second SPI reader.
Fixed post-empty completion gaps 0 (reference), 120, 480, 960 clocks;
active/idle starts at 120 and backs off to 480 after consecutive
nonproductive empty observations; reset on observed backlog/progress.
No delay on accepted batch release attempts or productive successor reads.
The maximum idle gap is 480 (960 for fixed960 exploratory) plus in-flight
serial snapshot time and externally imposed stalls. No qualified capture
threshold notification exists; no event-assisted pin assumption.
Select active/idle C as the factorial candidate before testing. Fixed
cadence sweep is exploratory; measure independently.

## Matched matrix

Seed 4194304, 50 MHz, H=4, firmware ARM=771, 240-clock frame cadence,
64-word preload and +14 frames on P1 and long, exact Phase 1 pad patterns,
same pause windows and origins, burst48, known finite tails. Reproduce
previous combined as 000 on new RTL with alias unused; verify old stock
as separately named arm. Use old source baseline receipts for exact
matching. Factorial 000/100/010/001/110/101/011/111 for p1 (1024),
long (2048), sparse (48), short (48), trickle (48; spacing 1600 clocks
with no preload, idle SPI), early and late (1024, original recurring
pauses), and 208-frame active0..3, passive0..3 and uart0..3 (same original
stimulus), subject to tool feasibility. Prioritize p1/sparse/short/trickle
factorial and 000/111 other rows; report explicitly unrun combinations.
C gap sweep 000 vs fixed120/480/960 on sparse, trickle, short, P1.
Use same absolute offered cycles and observe poll attempt entry,
snapshot completion, idle delay, memory demand/grant, commit, delivery,
application acceptance, ACK send/store/confirmation. Track all offered
and accepted by index, no silent drops.

+22/+23/+25/+70 stress with 208 offers at frozen timings, retain both
prior +23 expected-loss failures. New faster candidates may make +25
clean; retain original failure, add preregistered +35 and +70 to
require sticky loss and stop, +70 must have same first reject index 129
and 79 rejected. Test actual overflow during successor read,
lost ACK, busy and reset/epoch in unit and RTL where feasible.
No latency scores on faulted runs.

## Acceptance and analysis

For production the previous gate still requires p1 p99 <=454.206 us
(15% below published stock), >=95% stock useful goodput, no worse stock
max, >=7 free words at peak, no loss/duplication/order/cursor errors,
no transaction/byte regression on sustained, no more than 2x stock
transaction/byte sparse/short, no worse pause recovery. All gates hold
simultaneously. Never promote a candidate with changed frozen negative
expectation or blocked qualification; keep as experimental only.

A aims >=15% p99 reduction in sparse, short and trickle against matched
000, no worse max, >=95% goodput, >=7 free and <=2x transactions; on
continuous it must preserve 000 p99/max and goodput to within 1%,
headroom >=7, no loss. It need not improve already eligible batches.
B aims >=20% fewer metadata transactions and lower p99 sustained vs
000, no worse max, >=95% goodput, >=7 free, exact old interface.
C aims >=10% fewer nonproductive polls and no sustained p99/max
regression (within 1% measurement guard), >=95% goodput, >=7 free;
for sparse/short/trickle the scheduling tax may increase p99/max by at
most one configured maximum idle gap plus one snapshot time versus
matched same A/B, since the candidate trades serial link use for
observation latency. This is a separate diagnostic criterion, not
a relaxation of the production gate. Require idle recovery, no
productive work delayed, and measured bounded poll gap outside stalls.
No further thresholds after candidate timing is seen.

Reporting: raw per-frame ledgers, p50 median nearest-rank p95/p99/max,
goodput and sample size, service clocks per record, per-stage clocks,
poll counts and observation bounds, physical access counts, exact
slow-byte timelines, faulted counts, pad digests and ABI/SDK source hashes.
Use Verilator 5.049 and Icarus 14.0 native as available, cocotb 2.0.1.
Compare normalized events and frames, test invalid traces and independent
host checks. Target formal for changed decode and old ABI, fresh
local source audit and synthesis sanity if feasible. Prior decoder
blocker and physical source mismatch remain separate. No remote jobs,
publication or physical signoff. Review each branch and combination
before local commits.

Independent gate review: retain the original per-supported-row 15% p99,
no-worse maximum and transaction guardrails for production adjudication
across the entire matrix, even if a feature meets its narrower
diagnostic purpose. An age-neutral sustained arm or polling-only
bandwidth improvement remains experimental. The offline report may
audit the exact data of an unexpected-clean stress23/25 row, but keeps
the failing expectation XML and classifies it as a frozen-veto outcome.
The test itself continues to require loss at those boundaries.

Harness alignment correction: the compound binding saves 273 clocks before
the offered waveform starts, shifting the relative SRAM rotation phase
by one clock in initial smoke. Add 273 falling-edge clock periods after B
binding, before the measurement origin and before any offered bytes.
Record opening ticks and padding. The reference opening time, offered
traffic and configured pause stay fixed. Retain earlier unaligned
receipts as alternate-phase evidence; select only aligned B rows for
matched scoring. This correction preserves the transaction saving during
measured service and all frozen gates.
