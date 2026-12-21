# Phase 4 whole-chip pin coverage follow-up

Baseline `c9dfdd1b8011c29d4f09c9c1bbd5a5063e09c278`. The
[prior chip follow-up](PHASE4_CHIP_COVERAGE_FOLLOWUP.md) left 291 exact
pin directions on the local ledger. The [updated ledger](phase4_pin_followup_directions.tsv)
and [receipt](phase4_pin_followup_receipt.json) record each observed,
explained, and open direction.

The local count derives from the 379-direction partner partition, less
63 exact overlap hits and 25 chip-level closures. A separately reported
302-direction ledger was unavailable for exact comparison. The final
merge should union observed and explained identities from both checkouts.

## Directed evidence

The tests exercise SPI-host and pad behavior through the chip. Icarus
and Verilator both run the same test for every credited simulation.
Verilator 5.049 uses the archived force-instance wrapper with
`--coverage-toggle`. Each raw run must reproduce all 46,622 archived
identities after source-root normalization. The receipt records the
per-test hit counts, which can overlap.

| Family | Observed behavior checked |
| --- | --- |
| RX sample collision | Coincident linked and scheduled samples leave one published word, and all four units report and clear OVERRUN |
| TX stretch and cursor | All four units extend a clock phase while the pad remains low. Each unit separately holds and releases a GAP token at the cursor-range limit |
| TX linked and fraction | Preload, continuous word joins, select abort, fractional word boundaries, and scheduled actions produce the expected pad levels |
| TX pulse | U0 drives programmed symbol phases with the full eight-bit prescaler |
| BITSYNC delimiters | SE0 closes a receive frame, transmits both pads low for the configured length, and drives the following idle bit. A flag abort produces ERR before a later clean frame |
| BITSYNC queue and response | Wide queue data and the flag hold-back buffer retain bit order. Both programmed response levels and response lengths are checked |
| BITSYNC external join and readback | A queued word joins an external start. Readback modes produce distinct status words and the armed response drives for the programmed time |
| BITSYNC status | Under host backpressure, the first two readback statuses are retained and later arrivals signal OVERRUN. A simultaneous readback and SYNC event is delivered in that order |

## Structural evidence

- **Nine lean TX directions.** The reset and induction checks for
  `FULL=0` prove the inactive carrier cache and the zero PULSE countdown.
  The unit configuration supplies a constant-low carrier enable.
- **Four BITSYNC diagnostic directions.** A queue load cannot coincide
  with a queued bit leaving because the load requires an empty queue.
  A reset and one-step check for the listen-only invariant proves that
  the three-way status collision is impossible. Two-way collisions
  remain a separate directed case.
- **Four BITSYNC partial-word directions.** The reset and induction
  checks prove that `wn < 16` and every stored data bit lies below
  `wn`. A change of configured receive width comes from an accepted
  configuration-word write. The same gated write publishes the new
  width and makes restart visible before the next BITSYNC execution
  edge. A SETN override updates the width and explicitly clears the
  partial-word registers on the same edge.
- **Two U0 carrier countdown directions.** The counter proof is
  conditional on the carrier enable implying a period of at least
  512 fixed-point units. The exact configuration source forms the
  cached enable from the OR of bits 23 through 9. Its two write paths
  each OR the staged new slice and the other stored slice, with the
  same decoded write and staged values used for the two carrier words.
  The cache and carrier bits start at zero in the native two-state
  coverage build. The reset and one-step TX checks then keep
  `ct[24]` zero at the chip clock.

The front-end source hashes are the same 220 verified hashes from the
archive. This batch adds chip tests and evidence only. The active
coverage checklist remains open.

## Reproduction

The private pin archive contains the XML and raw counters for each
credited case, the Yosys scripts and logs, and the reconciliation
code. Use the project venv. From the checkout root, invoke the private
runner as `bash run.sh "$checkout" "$bundle" "$results" icarus "$case"`
and repeat with `verilator`. Run cases sequentially for Verilator.
The cases and exact cocotb test names are in the receipt.

Run the SAT scripts with OSS CAD Suite from the checkout root. Relocate
the scratch paths for the instrumented proof inputs as necessary.
The archived reconciliation command is
`python reconcile-pin.py "$checkout" "$bundle" "$results" <cases>`.

## Combined whole-chip result

Fourteen passing tests observed 272 of the 291 pin directions.
Structural results explain the other 19. The [combined ledger](phase4_combined_exact_toggle_ledger.tsv)
accounts for all 586 entries in the replayed starting inventory.
The [combined receipt](phase4_combined_exact_toggle_receipt.json) binds
515 observed and 71 explained directions with zero open. It applies
the archived 12-direction host-padding proof and counts each overlap once.

The whole-chip toggle ledger is ready for integration. The Phase 4
coverage checklist also requires the reviewed all-target functional
covergroup report and the source-line result on the integration revision.
This batch leaves that checklist and the official workflows unchanged.
