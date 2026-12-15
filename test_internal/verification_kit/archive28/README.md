# Historical showcase: admit the completed 28-case chain

This is an optional **receipt check**, not a simulator or a current-branch
readiness gate. From here, in the Linux Python 3.11+ project environment:

    python -B -m unittest -v test_admit28
    python -I -B admit28.py \
      --pin 63ccf2afaa0c6e50671043a945aedaaf4ad34c0e \
      --backend 'Tiny Tapeout Icarus 13' \
      --reports /absolute/path/to/repo/docs/reports \
      --initial /absolute/path/to/initial-18 \
      --memory /absolute/path/to/recovered-22 \
      --final /absolute/path/to/final-28

Use stationary, unchanged private acquisition trees with no symlinks.
The reports are phase3_main_official_green_48423713607.json and
phase3_main_showcase_replay_48448054962.json, in their original bytes.
The three roots represent distinct runs; a copy of the final root alone
is not sufficient. Keep their original source, PDK, package, manifests,
waveforms, decoder snapshots, receipts, logs, and terminal evidence private.
Only authenticated file lists are consumed; no simulator, scripts, or other
code from the evidence are executed. Do not use evidence as the code tree.

* Exit 0, HISTORICAL_MATCH: captures 3, peer 2, metamorphic 13, memory 4,
  personalities 6, on this single historical netlist. The one RTL-only
  ACK entry monitor must be excluded, never counted as a pass.
* Exit 2, BLOCKED: missing, altered, or inconsistent inputs. Any abnormal
  exit or missing result also grants no credit.

The checker authenticates the reviewed snapshots, including the isolated
memory retry and the final aggregation, rather than re-decoding or rerunning
the tests. It checks the inventory and preservation records, not every
unrelated file, simulator binary, or source ZIP. Old interrupted memory
outputs are not evidence. This does not qualify another commit, SDF, timing,
a new route, or signoff. The separate archive18 command remains partial.
