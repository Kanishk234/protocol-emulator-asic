# Checked native 16-bit RX coverage

Eight exact 16-bit words pass in both bit orders on native FULL=1 and FULL=0
units, with Icarus 12 and baseline-matching Verilator 5.053. All eight simulator
cases compare every DATA payload and its exact publication clock, require no
TX commands, and check no late/overrun flags. Input source hashes are stable
across each run. Non-palindromic payloads distinguish MSB-first from LSB-first.

| Exact component inventory | Original directions | Original zeros | Configuration hits | Additional RX hits | Source explanations | Proof explanations | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full pin | 7,426 | 1,473 | 871 | 60 | 36 | 0 | 506 |
| Lean pin | 4,404 | 1,395 | 237 | 66 | 695 | 94 | 303 |

These are disjoint classifications of original zero directions. RX alone hits
68 full and 66 lean zeros; eight full hits overlap the earlier configuration
run and receive no double credit. The 94 lean explanations come from the
separate [native disabled-state proof](PHASE4_LEAN_DISABLED_STATE.md), not
exercised traffic. No raw counter or original denominator is rewritten.
No component observation is transferred to chip or wildcard/per-unit coverage.

The [receipt](phase4_rx_word_coverage.json) binds all eight collectors, four
passing two-case XMLs, original/configuration/new raw hashes, exact native
identity inventories, shared sources, matching tool version and prior proof
receipt. Eighteen checker tests reject partial/wrong words, clocks, tags,
parameters, missing inputs, changed identities, wildcard credit and overlapping
accounting. The original source-line coverage receipt is unchanged.

`test_internal/pin/test_pin_rx_words.py` uses the native configuration latches,
input synchronizers, RX and one-subscriber producer bench. Each order receives
128 bits in eight words, including all-zero/all-one, alternating and asymmetric
patterns. This is finite drained-subscriber component traffic, not a new chip,
qualified netlist, arbitrary-stream or physical timing theorem. The original
simulator results and counters remain under ignored `build/phase4-rx-words/`.

Our separate functional workflow now includes full/lean RX-word jobs on both
simulators and retains both order collectors and raw coverage. Fresh remote CI
is pending. Chip, lane, remaining pin and wider matrix reviews remain open;
Phase 4 stays 3/9.

Recheck retained local evidence in the project venv:

```sh
PYTHONPATH=scripts/ci python scripts/ci/phase4_rx_word_coverage.py --verilator /path/to/matching/bin/verilator
```
