# TRIPWIRE latency contract · 2026-12-22 UTC

Frozen before local candidate measurements. Base 2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b.
Observe stock twice (minimal and detailed), compare transactions, pad digest,
service, delivery, confirmation, loss and end state. Check original clean P1
fixture. Hold tool versions fixed within each pair. Historical Verilator
5.049 / cocotb 2.0.1 numbers are comparison targets only. Seed 4194304,
50 MHz model, H=4, ARM_ID=771, stock 24 clocks/bit, 240 clocks/frame,
P1 payload sequence, same origin after opening. Single directed runs,
nearest rank and interpolated median, no p99.9. No physical claims.

## Matrix

* P1 repeated 1024 passive interval 19000, 64 preload +160 clocks then
  14 frames, fixed 48, known remaining tail. Compare stock, shared
  confirmation L4, adjacent postvalidation L3 if metadata material (>25%
  service), both. Compare payload splits with equal full contiguous reads.
  Material packing tax threshold 5% of service. No rate changes.
* P1 208 passive interval 4800 at +22/23/70 (stress only). Keep original
  64 and 48 controls. Require 22 clean, explicit loss at 23 and 70,
  same first reject and zero delivered at 70. No speed scores on loss.
* 2048 continuous, and recurring pauses during 1024 every 48*240*5
  clocks starting at service + 24000 or +31000 for 480 or 1440 clocks
  respectively. No preload for recurring, freeze starts of new SPI
  transfers inside windows, finish in-flight transfer. Record backlog,
  first return to pre-window occupancy and final drain. Compare L4.
* Sparse 48 at 2400 cadence and short 4x12 with 4800 extra clocks
  between bursts, no preload. Compare fixed48, fixed16, 48 or oldest
  observed age 2400 (first positive completed snapshot since drain,
  never restart on newer arrivals), and independent 480-clock gaps after
  empty attempts. Exercise smaller and age policies on sustained load too.
* Matched UART-only, passive and active SPI command/response fixtures,
  sweep offsets 0..3 clocks for 208 frames. Validate actual pads,
  results and service of both lanes. Record direct response separately.

## Ledger and vetoes

Cycles relative to post-open origin, run + epoch + offered index. Track
wire start, load/overrun, first SRAM demand, slot grant, read return,
payload store before publication, oldest and threshold commit, first poll,
payload span, fresh validation through SDK delivery, immediate caller
acceptance, ACK write request, physical release and confirming snapshot.
No overlap addition. Report useful B/s from first acceptance through last
delivery, and service cost through final confirmation. Include all bytes.
Historical check 1024 exact, 247 transactions, peak 121, p50/p99/max
416.19/534.36/541.82 us, 194322 B/s. Investigate endpoint differences.
No accepted production change without full exact ordered coverage, exclusive
ownership, epoch and fault checks, no premature reuse, busy/lost reply
and reset tests and corrupt trace detection. Preserve P2/P6 defaults.
Supported rows require no loss, p99 gain >=15%, max no worse, >=95%
paired goodput, >=7 free words, no increase in transactions per byte
except up to 2x on sparse/short for responsiveness. Recurring must
also drain by end and not worsen worst recovery. Active requires accurate
responses, no starvation or extra slot delay (eligible demand within 3
cycles, read return next edge). Investigate L1 if commit exceeds one frame
or dominates slow tails (>10%). Reject on regression, quarantine partial
wins. Any deviations and unavailable coverage must be explicit.
