# Executed validation evidence

This evidence qualifies infrastructure behavior only. No production physical
candidate was changed, hardened, promoted or declared qualified.

| Check | Executed result |
|---|---|
| Local suite | 61 tests passed: `source .venv/bin/activate; python -m unittest discover -s pdforge/tests -v` |
| First cloud validation | [46185303133](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46185303133), success, 30 tests at 5c11d107f166398226596fcdbd620bb6a0c5048f |
| Expanded cloud validation | [46207753425](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46207753425), success, 53 tests at f9a52e90bd6b247aca7a6521df943d48732602a2 |
| Final source conformance | [46209094438](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46209094438), success, 61 tests at 044ef08f5ecb1e28a501c264a36cccb99f878584; complete executable/config/fixture identity 8768eb98743726185ea599887230e36a18948cf3a1fde1bdc7ae47870dd00e5d |
| Remote result integrity | All three artifacts downloaded, matched GitHub digest and source/run/attempt/token, and accepted by the persistent ledger. Final validation additionally binds authenticated actor and the complete executable/config/fixture source manifest. |
| Remote cost evidence | First workflow elapsed 23 seconds; PDForge job 20 seconds. GitHub timing API returned zero billable milliseconds; this is recorded as provider output, not an invoice or price claim. |
| Synthetic anti-loop/recovery | 13/13 categories exercise mechanism stop, family block and reviewed reset; typed failure classification 13/13 with explicit fixture limits |
| Cross-objective behavior | Setup improvement with hold regression rejected; alternation triggers re-diagnosis; missing metrics/correctness/constraints cannot pass |
| Native smoke | Yosys 0.66+179, e74db6dea; fixed toy counter, ten generic cells; about 0.125 s wall / 0.127 s child CPU in provenance-bound rerun |
| Codex CLI | 0.172.0 authenticated; successful cited synthetic electrical diagnosis, no execution tools, isolated state, 32k token reservation; final provenance-bound run used 12,354 input + 174 output tokens |
| Knowledge | Seven pinned reference records; fresh bounded fetch conformance and citation/tamper tests passed; six skills passed bundled quick validator |
| Existing infrastructure | `verify_integrated_candidate.py` and `audit_promotion_inputs.py` passed read-only; no new signoff asserted |

Final source conformance passed with receipt SHA-256
`5d4a991df78db77ee4725de392bff779f5c4f5a7071830adc5e67ecadee3065e`. The initial incorrect-revision dispatch and two
failed CLI probes remain failed in the ledgers; no failed probe is counted as a
successful run.

## Known-label historical report replay

SE0 official 45926954285 archive SHA-256:
`12eb42aa16a457521039604eca2a6f750ffe34b20142b675dcbdac34d1f8dd36`.
Screen 45921497134 archive SHA-256:
`5c2c0683590001b7468f7cceb9e06307dfb479e4a5ef66c1b82d9315d33d495a`.
Archives and metadata remain in ignored local scratch.

Reproduced 1,000 reported setup paths, 52 unique failing endpoints, -1.437336 ns
worst reported setup, -19.197251 ns observed negative endpoint sum, one common
launch and 152 transitions on the worst path. Fast hold report minimum +0.150384 ns.
The observed negative sum matches the documented TNS; completeness is not assumed
from a truncated report.

Verified the screen's pinned engine and all 35 candidate input hashes, plus the
frontier hash in its audit result. Reused the repository's functional-frontier
parser. The matching `_47918_` to `_49360_` path lost 4.072649 ns from +2.635313 ns
to -1.437336 ns. Arrival grew 4.401043 ns; required time grew 0.328395 ns. Largest
reported data increments: `_25163_/Y` +0.409893 ns, `_25147_/Y` +0.341649 ns,
`_25040_/Y` +0.288957 ns. These match the archived engineering report.

This is a known-label parser/path-reasoning regression. Full official input-map
compatibility was not independently reconstructed; cell increments do not by
themselves establish parasitic root cause. There is no measured autonomous closure
rate, ordinary-Codex comparison, physical PPA gain or generalized causal accuracy.

## Reproduce and resume

Use README's commands and inspect `pdforge/.local/{campaign,agent-campaign}.sqlite`.
The ledgers retain submission intent, tokens, source identities, observations,
reviews, measured usage and failure history. `export` includes policy/events.
See STATUS and MIGRATION before enabling a new provider or raising autonomy claims.

## Native flow and physical recovery (2026-11-29)

Run46290628280 at a255cdd5 completed counter RTL-to-global-route and native
checkpoint continuation from STAPrePNR. Clean/resumed DEF, netlist and SDC hashes
match exactly; checked finite metrics match. Fresh three-corner STA repeated twice
passed all setup/hold/electrical gates. Result SHA:
e6bc8bc06d3843141db23c07b8329975db0d84662b0578babcd7d0572d01364a.
Native scope is that dependency/stage, not arbitrary full-chip checkpoint reuse.

Rootless exact OpenROAD payload executes in a read-only network-isolated namespace.
Actual version matches dcf36133a369abc8f3c5e5738cd4d82e4903c0e0. Full OCI metadata
extraction encountered three retained failures and is blocked; this narrower
working Nix payload must not be described as a completed Docker-image installer.

Native physical fault controls executed on the actual counter checkpoint:
off-site placement was detected by DPL-0006/DPL-0033. Broad legalization fixed
legality but changed unrelated placement and was rejected. A geometry-derived
row/site snap restored identical DEF; native placement and both power nets passed.
Deleting power vias triggered real PSM-0038 connectivity warnings; native PDN
regeneration from the unchanged recipe restored identical DEF, placement and signal
connectivity. Campaign command changes mechanism from measured feedback and
reuses hash-verified results on resume. These are deterministic native failure
controls across placement and power distribution, not historical autonomous
closure or a model superiority study. IR-drop/EM/DRC/LVS remain unqualified.

Real SE0 CLI replay joins all432 selected data instances and380 nets, with no
missing SPEF networks. DEF inventory is101579 components /42932 signal nets;
comparison against native OpenDB agrees on all101579 placements and380 selected
net degrees with zero mismatches. No RC-first-moment equals full STA claim.

Clean-worktree offline wheel install at a9a569ec passed in a new venv and the
installed console uses site-packages. Project-local skill installation passed
validation. Fresh model gpt-6.1-sol automatically discovered the skill, but tool
execution failed with gRPC BrokenPipe; actual use did not pass. Reported usage
143507 total input/output tokens exceeded the32k reservation, so that campaign
is stopped. CLI0.172 weighted rollout accounting excludes cached prefill; our
ledger includes it. Do not claim the CLI flag strictly caps aggregate cached-input
tokens. Transcript SHA7a6601dcf34f4b54a55300ca01c805a0471457c79165e911c380ac4e14f64bd5.
No further calls from that campaign. Private project-local helper sandbox startup
works without a model request; the fresh-session runtime failure needs further
causal isolation before labelling it a permanent external service blocker.

## 2026-11-29 — historical electrical/antenna recovery and clean integration

Fresh native three-corner before/after audit passed for the final historical
root-mode repair. Fanout1→0; intermediate antenna collateral0→1 rejected and
recovered to0 using one passive diode. Slow functional setup0.917259→0.926589 ns;
fast hold0.125274→0.128613 ns. All final slew/cap/fanout/antenna counts are0.
Native structural refinement preserved43,190 original cells/221,376 pins/45 ports
modulo one identity buffer and one passive diode, checked against all three
Liberty models. Evidence0087620d92ae62f48d4065c182de07842fe675f238b13e4ba792bf799afde1ee;
corner audit798ea6a5d9038630ebc07289aa65ad2084ad41779d96f43aa8c684a4506034e4.
Summary: pdforge/reports/historical-fanout-recovery.json. Full exclusion-policy,
repeated final screen, detailed-route/extracted/DRC/LVS qualification remain open;
no autonomous model-superiority claim. A redundant audit was refused by the
fingerprint guard before execution; no nonce/renaming override was used.

Integration-only diff applies cleanly to main revision1e3dc667120bbbe54f521e7da0ca4a39bd607d0a
in /tmp/pdforge-integration-1e3dc667 on dedicated pdforge/integration-1e3dc667.
Offline wheel install and installed CLI doctor/mock-resume pass;128 tests pass
after fixing first-use agent output-directory creation. The first clean test
correctly exposed3 directory-dependent errors; fixes use an empty temporary
workspace regression. Source and installed skill discovery require no local EDA.
Native snapshot/proof CLI is reusable and caches verified terminal evidence.
First snapshot attempt could not start namespaces in the default sandbox;
CPU was unknown, corrected in the ledger, and no reservation was refunded.
Authorized namespace execution passed. No production RTL, physical config,
official gates, main, other developer branch, or phase checklist changed.
Next: ingest the active full-chip candidate/baseline, enforce campaign budgets,
and measure whether agent-selected changes improve real engineering outcomes.
