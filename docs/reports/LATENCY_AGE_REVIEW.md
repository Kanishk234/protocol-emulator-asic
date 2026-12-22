# L2 count-or-age independent review Â· 2026-12-22 UTC

## Verdict

**Measured, keep as experimental policy, defer SDK integration.** The corrected
count-or-oldest-observed-age policy meets the frozen sparse and short workload
gates, with 48/48 ordered bytes and zero rejects in both. It does not meet the
15% p99 improvement gate for P1 sustained traffic. The earlier fixed-16
sustained run rejected 847 of 1,024 offers and returned only 48 bytes, so a
blanket batch-size reduction fails the loss and throughput contracts.

The three corrected age ledgers passed an independent replay of every read
decision, including unsuccessful polls. The saved stock and age rows have
identical offered pad SHA-256 within each workload. Age policy remains a
test-only application loop over the existing Reader, with no change to firmware,
RTL, or the production Reader API. Fresh Verilator 5.049 and Icarus 14.0
replays (cocotb 2.0.1, seed 4194304) produced byte-identical corrected V3/I2
ledgers for all three age workloads. Age combined with fused/IRQ release
remains untested. Retain the V1 age receipts as superseded
experiments. There is no new production qualification from this review.

## Matched measurements and gates

Acceptance to SDK delivery at the modeled 50 MHz clock, with 2400-clock
(48 us modeled) observed-age threshold. Each row is one directed run, with
the sample count equal to delivered bytes.

| Workload / policy | p50 us | p95 us | p99 us | max us | B/s | peak / free | SPI tx | Accepted / rejected / delivered |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Sparse / stock48 | 1300.22 | 2332.22 | 2428.22 | 2428.22 | 19768 | 48 / 80 | 225 | 48 / 0 / 48 |
| Sparse / fixed16 | 454.24 | 805.70 | 822.78 | 822.78 | 20498 | 18 / 110 | 219 | 48 / 0 / 48 |
| Sparse / age48 | 107.16 | 158.56 | 162.06 | 162.06 | 20630 | 5 / 123 | 235 | 48 / 0 / 48 |
| Sparse / gap480 | 1310.86 | 2342.86 | 2438.86 | 2438.86 | 19681 | 48 / 80 | 159 | 48 / 0 / 48 |
| Short / stock48 | 436.30 | 683.50 | 693.10 | 693.10 | 69254 | 48 / 80 | 61 | 48 / 0 / 48 |
| Short / fixed16 | 182.80 | 266.80 | 272.62 | 272.62 | 79132 | 25 / 103 | 55 | 48 / 0 / 48 |
| Short / age48 | 134.89 | 168.14 | 177.74 | 177.74 | 79255 | 24 / 104 | 56 | 48 / 0 / 48 |
| Short / gap480 | 429.88 | 677.08 | 686.68 | 686.68 | 69902 | 48 / 80 | 45 | 48 / 0 / 48 |
| Sustained P1 / stock48 | 416.19 | 520.96 | 534.36 | 541.82 | 194322 | 121 / 7 | 247 | 1024 / 0 / 1024 |
| Sustained P1 / age48 | 416.19 | 520.96 | 534.36 | 541.82 | 194322 | 121 / 7 | 247 | 1024 / 0 / 1024 |
| Sustained P1 / fixed16 | â€” | â€” | â€” | â€” | â€” | 128 / 0 | 33 | 177 / 847 / 48 |

The age policy lowers sparse p99 by 93.33% with a 4.44% rise in SPI
transactions and 4.36% higher useful goodput. Short p99 drops 74.36% with
8.20% fewer transactions and 14.44% higher useful goodput. Both meet the 15%
p99 reduction, maximum latency, at least 95% goodput, at least seven free
words at peak and up to 2x transactions-per-byte gates. Sustained P1 remains
identical in throughput, occupancy, transaction count and all four latency
percentiles. The smaller threshold and polling-gap arms use the original V1
receipts, which were unaffected by the age correction. No percentile or
throughput is computed for the fixed-16 loss arm.

The age threshold is measured from the first completed validated snapshot
that observes the next unread record. It does not provide a wire-start,
physical-commit, or delivery deadline. In the sparse age run the maximum
commit-to-first-observation lag among batch-oldest records was 2439 clocks.
For short it was 1751 clocks. For age-triggered reads, actual call start was
454â€“774 clocks after expiry in both sparse and short, because a serial poll or
release can already be in flight. Sustained P1 began with preload and additional
pause, and queued full batches dominated. Its longest observation-to-poll delay
after age expiry was 12114 clocks.

## Independent age-decision replay

Used the raw transaction sequence to reconstruct every metadata observation,
rather than inferring the age solely from successful deliveries. For the
standalone nonfused age policy a cursor read is immediately followed by a
direct flags read. The observation timestamp is the **end** of the flags
read of the successful pair. Determine whether the pair occurs during an
outstanding release or serves as the final validation of the payload about
to be delivered. Every other pair is a read poll.

Replay verified 32/32 sparse polls (13 empty), 10/10 short polls (6 empty)
and 22/22 P1 polls (0 empty). The short-traffic correction is visible for
the batch beginning at cursor 24. The preceding release probe observes a
newer commit by clock 17052, even though cursor release is pending. The
deadline is 19452 and the next eligible poll begins at 19906. The third
batch is delivered at 23831. The superseded V1 version missed that
observation and started its age clock after a later observation.

The independent all-poll oracle is retained in
`test_internal/chip/latency_age_oracle.py`. From the repository root with
the project virtual environment active, reproduce all six audited rows and
mutation checks using:

```powershell
python test_internal/chip/latency_age_oracle.py runs/V3/sparse-age/ledger.json runs/V3/short-age/ledger.json runs/V3/p1-age/ledger.json --mutations
python test_internal/chip/latency_age_oracle.py runs/I2/sparse-age/sim_chip/ledger.json runs/I2/short-age/sim_chip/ledger.json runs/I2/p1-age/sim_chip/ledger.json --mutations
```

### Scorer correction and negative controls

Before adding the all-poll oracle, an offline mutation changing a
delivered batch minimum to an incorrect threshold was rejected by the
scored gate. However, removing all empty poll records or corrupting the
minimum, cursor, and observed commit in an empty poll was accepted.
The retained stricter oracle catches both as well as rewriting an
age-triggered threshold to stage a deadline restart on newer arrivals.
Each of those three dedicated controls was rejected on both the saved
Verilator and Icarus sparse age traces. The oracle complements the existing
ledger scorer, which verifies the physical SRAM accesses, payload data,
faults, and cursor samples.

The application loop still assigns the time of delivery to the next oldest
outstanding record if the post-read cursor shows backlog. In sustained P1
an earlier pre-read snapshot sometimes already observed that record before
the preceding delivery. All observed calls nonetheless make the same
threshold decisions as replay from the earliest snapshot because release
takes longer than the age threshold and every subsequent payload is
already eligible at 48 words. This coincidence is insufficient for a
general-purpose SDK implementation.

## Integration recommendation

- Retain the age policy in the simulator and document the measured sparse
  / short tuning outcome. Fixed-48 remains the safe tested default for
  sustained P1 traffic. There is no evidence for making age a generic
  host policy default under an independent producer rate or an unknown
  real-time operating system scheduling delay.
- If productizing an opt-in policy, preserve the earliest observation of
  each remaining logical sequence range across read and release snapshots,
  including an outstanding batch and newly observed successors. Use a
  monotonic clock with explicit units. A larger validated committed cursor
  can extend the observed range and cannot restart the older deadline.
  Reinitialize only on a validated new epoch, explicit abandonment, or
  actual exhaustion of that record range.
- Maintain the one-owner rule, application handoff before release, exact
  release confirmation, epoch and sticky fault checks. Expose a bounded
  tail flush separately from the age threshold because the benchmark
  knows the total record count while a live stream often does not. An
  expired threshold may enable a small read but cannot promise a
  deadline during a blocked transport or application pause.
- Verify the future standalone API with deterministic clock injection,
  partial batch consumption, repeated/empty observations, late observation
  during release, observation before payload, arm end/reset/rearm, missed
  and ambiguous writes, wrap, sustained overload, and compositions with
  both optional release mechanisms. Then replay the integrated policy on
  both simulators, and apply the existing frozen performance and loss
  gates. The current fused-overflow and host fault suites test release
  machinery, not a production age tracker.

## Receipt provenance

All paths relative to the latency checkout. XML records each contain one
passing testcase and seed 4194304. Raw traces include each input frame and
cycle timestamps. Verilator versions come from adjacent run.log files.
The independent replay was executed with the project virtual environment
on the existing V3 and I2 files. The three I2 age receipt files are
byte-identical to their V3 counterparts and have the same SHA-256 below.
No simulator rerun or production source change was necessary for this review.

| Ledger | SHA-256 |
|---|---|
| runs/V0/sparse-stock/ledger.json | 1e74a1221ffa800cdba4ced24bc599b95ecc5e71a2f4959fb083eab4a77cb315 |
| runs/V3/sparse-age/ledger.json | 9e3b83f833df3894f9beb83a3d421d33e012f64d43a07bb932e26baff2fea78e |
| runs/V0/short-stock/ledger.json | 0c061007c4004e77aabf4422f418e50b7b1b2b4fdfe9666af79699b136b432ce |
| runs/V3/short-age/ledger.json | c5477a350785d3d08de8069e30fefb73ccdd9112d05d9c1e527b50384a745d9c |
| runs/V0/p1-stock/ledger.json | 857d7fbe3c233597eaf4be67ddcfe9535c88ce3e500d6caac6076467d26c09b0 |
| runs/V3/p1-age/ledger.json | 25a8d3e97dbae045543eb9140c2260d83f2a8660898ac383ef6ffcefdf978970 |

The V3 corrected age and I2 corrected age receipts share the recorded hashes.
Compare by complete JSON equality as well as the hash.
