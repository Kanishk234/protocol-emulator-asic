# Optional historical gate receipt check: 18 of 28

This standalone check accepts **one sealed, partial snapshot**. It cannot return
success, satisfy the main readiness gate, or accept a newer design. The two
official reports define the reference and named selection, not local results.
No simulation, synthesis, download, or execution of evidence occurs.

Use Linux and the project Python 3.11+ virtual environment, from this folder:

    python -B -m unittest -v test_admit
    python -I -B admit.py --evidence /absolute/path/to/snapshot \
      --reports /absolute/path/to/repo/docs/reports \
      --pin 63ccf2afaa0c6e50671043a945aedaaf4ad34c0e

Use the original, unmodified bytes, no symlinks or line-ending conversion.
The reports are phase3_main_official_green_48423713607.json and
phase3_main_showcase_replay_48448054962.json. The private snapshot must
retain source-run.json, inventory.json, phase3-local-18.{json,sha256},
the original candidate input, recording and decoder files, four model
files across candidate and pdk, submission/tt_submission/tt_um_tripwire.v,
build/phase3-replay/{identity,compile}.json, receipt_GROUP.json and
results_GROUP.xml under the same build directory, and GROUP.{began,ended,
exit,sha256,decoder,log} at the root. GROUP is captures, peer or metamorphic.
Exact sealed hashes in admit.py are not user-configurable. The snapshot,
logs, original ZIPs, traces and netlist are not part of the patch.

* Exit 3 / PARTIAL: all named local results match (3 captures, 2 peer, 13
  metamorphic). Memory (4) and personalities (6) are **not admitted**, even
  if later artifacts coexist. The RTL-only ACK entry path is not one of 28.
* Exit 2 / BLOCKED: missing or inconsistent inputs, wrong pin, or unreadable
  artifacts. Any abnormal termination also grants no credit.

This checks byte identity against prior review, not independent acquisition.
It verifies the inventory seal, not the original ZIPs or SDF contents again.
Model, source, netlist, capture and referenced VCD bytes are rehashed; decoder
logs are authenticated, not replayed. This is functional evidence only, not
a fresh route, SDF annotation, timing/power signoff, or current-branch pass.
