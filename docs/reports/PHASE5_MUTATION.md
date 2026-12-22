# Frozen-design mutation replay

The maintained catalogs inject one fault at a time into scratch copies
of the frozen RTL. The runner first checks the corresponding unmodified
baseline. A mutant earns detection credit when the same test inventory
runs and a behavioral assertion fails. The
[source-bound receipt](phase5_mutation.json) records fault labels, mutated-file hashes,
first failing test, baseline test counts, batch hashes and earlier
non-detections.

| Block | Detected | Catalog size |
| --- | ---: | ---: |
| Lane | 15 | 15 |
| Channel/fabric | 10 | 10 |
| Pin units | 87 | 87 |

The initial replay found stale edit patterns after the RTL freeze
refactors. Updated those patterns for the frozen source. The channel
selector fault only truncates values with bit 3 set. The previous test
used selector 7, so it passed on the fault. The expanded test steps
through all invalid four-bit selector values and detects the wrap.
The PULSE fault requires a lean unit. The idle-end fault exceeded the
full-suite time budget and was detected in the focused BITSYNC suite.
The SE0 mutation now affects the active merged output path as well as
the fallback expression. It fails the full pin suite.

Run from the project venv with Icarus on PATH. Run the full blocks
sequentially. The targeted pin commands give the detectors for IDs
whose broad dispatch was ineffective or much slower.

```sh
scratch=$(mktemp -d)
python scripts/phase5_mutation.py lane "$scratch/lane"
python scripts/phase5_mutation.py chan "$scratch/chan"
python scripts/phase5_mutation.py pin "$scratch/pin"
python scripts/phase5_mutation.py pin "$scratch/lean" --only 22 --full 0 --module test_pin_full
python scripts/phase5_mutation.py pin "$scratch/idle" --only 26 --module test_pin_bs
python scripts/phase5_mutation.py pin "$scratch/rx" --only 10 --module test_pin_rx,test_pin_rx_lengths
python scripts/phase5_mutation.py pin "$scratch/rearm" --only 25 --module test_pin_bs,test_pin_bs_b3
```

The rates describe these 112 curated injections and their recorded
harnesses. Coverage, proofs and fault detection retain their own scopes.
