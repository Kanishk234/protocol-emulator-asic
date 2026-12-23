# Phase 2 experiment archive

The complete pre-cleanup repository is preserved at commit `9b440582c489b228f8306a137f3a722bdfa8ed2a` on branch `archive/phase2-experiments-20261118`.

[Browse the frozen experiment tree](https://github.com/Kanishk234/protocol-emulator-asic/tree/9b440582c489b228f8306a137f3a722bdfa8ed2a) · [Full historical worklog](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/WORKLOG.md)

The archive contains the exploratory timing screens, route replays, patches, proof receipts, synthesis benches and superseded reports. They record experiments, including failures; they are not the current build instructions. Use a separate checkout at that commit to reproduce one. Do not copy an old physical recipe over the qualified main design.

`phase2-files.json` lists every retired tracked file and its original path. Current qualification evidence remains in [the baseline](../BASELINE.md) and the retained reports. Git history is preserved; no history rewrite is part of cleanup.

## Retired experiments

The [original `spikes/` tree](https://github.com/Kanishk234/protocol-emulator-asic/tree/a0e92ed76cf2c2b2d6b4ab00605a3307fdfceeba/spikes) has the older route receipts and candidate notes. Use that revision to replay the original commands and paths.

Today the repository audit reads the [original qualification manifest and reference config](qualification/). Their contents retain the original hashes. The [status-merge fixtures](../../scripts/fixtures/status-merge/) are patches used by the screen and candidate checks.

The [cache and antenna receipts](qualification/cache-final-antenna/)
record the Phase 2 route, extraction, replay, signoff and warning reviews.
