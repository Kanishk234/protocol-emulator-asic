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
