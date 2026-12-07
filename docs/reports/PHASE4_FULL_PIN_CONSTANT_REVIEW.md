# Full pin-unit constant and diagnostic review

This bounded source review explains **36 of 1,473 original zero directions**
in the full pin-unit baseline. **1,437 remain unresolved**. All **7,426 native
direction records** and every hit count are preserved. This is source review,
not new simulation coverage or formal proof.

| Reviewed identity | Original zero directions explained |
|---|---:|
| Constant bits of BITSYNC status encodings | 28 |
| Ordinary RX DATA/EVENT tag bit zero | 4 |
| Combinational open-drain/free-producer diagnostics | 4 |

The [receipt](phase4_full_pin_constant_review.json) binds the original raw file,
baseline receipt, exact source files, definitions and harness. The raw SHA256 is
`6e7949c92da6d9d7d5b39fbdf31df0d8429cb8545de34caa4d9d3e2442580d1d`.
Classification requires exact native file, hierarchy and parameter-page names;
chip, vendor and wildcard groups are not credited.

`st_second_data` selects only 0x9001 or 0xC001: every bit except 12 and 14 is
constant. Those two dynamic bits remain unresolved. `st_nd[15]` is one in
every explicit branch, including its correctly sized 11-bit line-count
concatenation; `st_wait_data[15]` selects between two such ones. Ordinary RX
emits DATA=0 or EVENT=2, so its tag bit zero and the unit's direct `tag_h[0]`
view are zero. This does not classify BITSYNC tags or the unit's final tag mux.

The `od_drives_high` diagnostic is zero because an open-drain `a_out` is zero.
`load_not_free` is zero because ordinary RX gates publication with `rx_free`,
and each BITSYNC publication branch gates with its supplied free input; the
unit supplies `rx_free && !load_h` to BITSYNC. The checker validates those
connections and expressions together. Neither diagnostic is a new functional
test or an assertion-failure-path stimulus.

Seventeen tests pass. Negative controls change a status literal, concatenation
width, tag, release gate, subunit connection or open-drain expression; each
must invalidate review. Context and width tests preserve dynamic status bits,
timers, state, CRC and overflow qualifiers as unresolved.

## Remaining directed-test targets

| Native group | Remaining zero directions | Useful next stimulus |
|---|---:|---|
| BITSYNC | 421 | Exercise status queuing and overflow under a blocked RX subscriber; `st_d` has 24 zero directions, and `st_second`, `st_third`, `st_overflow`, `st_clash`, `ovr_set` have no observed transitions. Check exact delivered statuses and excess-status loss reporting |
| Configuration | 227 | The `g_word` stored configuration bits account for 174 zeros. Use checked writes across unused high symbol/timing/CRC field bits, keeping waveform claims separate from configuration-path observations. `g_sample_delta.next_period/next_sample` retain 29/22 zeros |
| TX | 371 | Cover wider valid timing/prescaler/pulse/carrier values, reset/restart and admission boundaries. `ct` has 40 zeros; `q_uf` has neither direction observed. Do not call high timer bits constant because existing tests use short periods |
| Ordinary RX | 172 | Add a timed SAMPLE coinciding with an automatic RX sample: `smp_lost` has neither direction observed. Check normal-sample priority and OVERRUN. Wider words/data and prescaler settings address `fw`, `fw_add`, `pr` and timing slices |
| Unit views | 223 | Retain these as separate native counters; source aliases of unexercised timing/CRC inputs are not new per-instance evidence |
| Pin I/O | 23 | Explicitly exercise attached/unattached pin selections and the currently quiet pad bits; `a_on` lacks its falling transition |

These are targets, not guaranteed reachable-bin claims. In particular,
`q_clash`, counter high bits and other state constraints need their own
reachability or invariant review. No state is excluded merely because a current
test has never reached it. No counters are pooled with lean or chip runs.

Run against the retained baseline with the project venv:

```sh
python scripts/ci/phase4_full_pin_constant_review.py
```

`--recorded-source-root` supports original raw files from another workspace
without editing their contents. Output is
`build/phase4-full-pin-constant-review.json`. The overall coverage gate and
Phase 4 remain open.
