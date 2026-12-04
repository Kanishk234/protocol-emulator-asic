# Phase 4 verification preflight

Entry revision: `e357898`, with all six push workflows green. Phase 3's official
main GDS and source-bound formal, replay and FPGA evidence remain the baseline.
No RTL, physical configuration or official workflow is changed by this work.

The infrastructure table below records the entry findings. Subsequent local
results are in the [coverage report](PHASE4_COVERAGE_BASELINE.md),
[UART proof chain](PHASE4_UART_SERVICE_LEMMA.md) and
[I2C hold lemma](PHASE4_I2C_ACK_HOLD.md). They do not close the remaining
functional-coverage or full L5b requirements.

## Scope decisions

D-197 applies the existing November 30 cutoff: defer the expanded CAN node and
additional peer/speed work. The already-tested CAN standard-frame/ACK example
remains. This closes only the decision item, not another Phase 4 gate.

The user approved D-198 before implementation. I2C formal properties now require
ACK/NACK setup before the corresponding SCL rising sampling edge and hold
through SCL-high. Holding SDA low is distinguished from changing SDA while high.
Peer, addressing, reset, clock and setup/hold premises must be explicit.

## Infrastructure findings

| Required work | Existing evidence | Work still needed |
|---|---|---|
| 100-million-clock L2 | A one-million-clock deterministic four-byte RX-priority run passed | The scheduled nightly does not run RTL lockstep. Add a source-bound campaign with explicit actual counts and seed identity |
| Code coverage | Ordinary Verilator regressions pass | Start the existing 55-case chip suite with line/toggle coverage; measure project RTL before proposing exclusions or new tests |
| Functional coverage | Tests contain assertions and directed scenarios | No cocotb-coverage covergroup collectors were found in test_internal/tools. Define runtime collectors and legal-bin accounting against VERIFICATION section 7; test presence is not measured bin coverage |
| Program-specific formal | Native block/composition proofs and finite waveform checks pass | Bind the shipped images and legal environment, then prove I2C, UART RX and SPI target behavior. Reusing a block proof does not complete L5b |
| Reaction and isolation | Scheduler and fabric-boundary evidence exists | Complete the stated end-to-end F-SCHED-3 and F-ISO-1 scopes with explicit bounds; do not promote earlier partial results |
| Optional third-language checks | D-021 makes L9 lower priority and allows an explicit cut | VERIFICATION still has a conditional H2 entry. Resolve the go/no-go or record an authorized cut before freeze; no L9 completion is claimed |

## Long lockstep campaign

The new test stimulus keeps the existing 8N1 timing. With no seed it reproduces
the original four-byte stream bit for bit. A configured seed varies payloads
using a deterministic mixer. The same legal pin stimulus is supplied to the
independent model and actual RTL, whose post-edge snapshots are compared.

The manual `phase4-lockstep` workflow runs twenty distinct seeds, each for five
million compared clocks, with at most four jobs active. The aggregate accepts
exactly 100 million clocks only when every shard passes, uses the same committed
source/tool identity and has matching XML/log evidence. Missing, repeated,
short, dirty, wrong-seed or failed shards cannot count as completion. Synthetic
receipts in helper tests are not published simulation evidence.

This is an aggregate long seeded RX-priority workload, not one continuous
100-million-clock trace, random-program exploration or coverage closure. The
other Phase 4 checks remain necessary. The campaign has no pass claim until
the actual aggregate is complete.

Local preflight: the seeded 2,048-clock test passes with zero divergences;
the receipt wrapper also passes a 2,048-clock smoke run, marked as uncommitted
source and ineligible for the campaign gate. Fourteen helper checks cover
legacy stimulus compatibility, legal framing, seed variation and campaign
rejection controls. Both clean baseline scenarios pass, with priority-flip detected at compared clock 99 and cursor-off-by-one detected at directed clock 326. A repeat smoke on the final seed mixer also passes. Coverage collection remains in progress. Compiler images/reports and 53-bit slot words for UART, SPI target and guarded I2C memory are materialized locally as proof inputs, not credited as proofs.

## Program-proof environment

The first [UART service lemma](PHASE4_UART_SERVICE_LEMMA.md) passes locally on
the actual compiled lane image and native channel producer/blocking consumer:
unbounded service/data safety, valid/error-frame reuse covers at depth 24
and a detected missing-dequeue fault with a concrete trace. It abstracts the
pin receiver and full fabric network, so L5b remains open.

The later source-bound UART composition also reruns native receiver cadence and
the native RX contract, connecting completion spacing to the lane acceptance
bound. Its local receipt records the conditional no-overrun derivation and the
remaining review/fixed-config wire-frame evidence. Direct combined proofs timed
out and are not credited. See the service report for the complete premises.

UART RX needs an explicit host-output service assumption: finite buffering
cannot promise no overrun under an indefinitely blocked host. SPI target data
validity needs declared CS/SCK timing and a defined source of transmit data.
The guarded I2C memory personality needs the addressing, bus and service
premises already exposed by the Phase 3 deadline work. These are inputs to the
proof contract, not reasons to suppress a failing assertion.

The December 6 freeze date is the original planning target. Exit requirements
are preserved; no task is checked merely to meet that date.
