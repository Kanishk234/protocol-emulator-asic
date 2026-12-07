# Lean disabled-state proof and exact coverage overlay

Native `trw_pin_tx` with FULL=0, USE_LEVEL_CACHE=1 and FRAC=8 keeps carrier/PULSE
state `ct`, `cph`, `pt`, `ps` and `pl_ph` zero after its first synchronous reset.
The proof permits arbitrary configuration, optional-field values, restarts,
live changes, tokens and pin inputs. It does not infer constants from zero
coverage or transfer the result to FULL=1.

The [proof receipt](phase4_lean_disabled_state.json) records unbounded ABC PDR
PASS in 0.621 seconds and two native SHIFT/CLKGEN acceptance covers in 1.021
seconds. Three actual BMC FAIL/VCD controls corrupt reset state, enable carrier,
or enable PULSE (0.629/1.174/1.287 seconds). The observation port is read-only;
stripping it restores native functional source byte for byte. All source,
proof-log and fault-witness hashes were independently rechecked.

The [coverage overlay](phase4_lean_state_review.json) explains **94 additional
retained zero directions** in the exact lean component, leaving **369 unresolved**
after the earlier configuration observations and source explanations:

| Accounting for the original 1,395 zeros | Directions |
|---|---:|
| Newly exercised by configuration tests | 237 |
| Previous scoped source explanations | 695 |
| Additional post-reset proof explanations | 94 |
| Still unresolved | 369 |

The 94 are `ct` 50, `cph` 2, `pt` 24, `ps` 16 and `pl_ph` 2. All 4,404 original
native direction records, hit counts and raw hashes remain unchanged. These
proof explanations are not new exercised hits. Shared timers such as `bt`,
`cn`, `eq` and `er` remain dynamic and unreviewed. No chip/wildcard/per-physical-
instance inference is made, and no whole coverage exit item is closed.

The overlay validates exact native file/hierarchy/parameter-page/bit bounds,
the baseline and directed raw identities, current directed-test source and
artifact bindings, complete proof inventory/parameters, covers and all three
fault witnesses. Twenty-two tests reject scope/width mistakes, stale inputs,
bounded results and missing evidence. Earlier source-only review remains
unchanged; the proof is a separate overlay on its unresolved points.

Run in the project venv, with the pinned CAD Suite appended to PATH for formal:

```sh
python scripts/formal_lean_disabled_state.py
PYTHONPATH=scripts/ci python scripts/ci/phase4_lean_state_review.py
```

Raw evidence stays ignored under `build/formal_lean_disabled_state/` and
`build/phase4-lean-state-review.json`. Our separate formal workflow includes
the accepted invariant; local additions still need fresh remote CI. Phase 4
remains 3/9.
