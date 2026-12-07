# Wide native BITSYNC frame coverage

December 7, 2026. Sixteen native cases pass: eight configurations each on
Icarus and original-matching Verilator. General pin primitives and qualified
RTL are unchanged. This does not reopen deferred expanded CAN.

External NRZ frames use no stuffing or CRC, lengths 2,047/1,365/682/31 and SETN
encodings 0/5/10/31, in both bit orders. The suite checks every published DATA
word, final EVENT verdict, exact publication clock and the two real command
takes. All frames complete, including the maximum 11-bit FRAME count. No
unexpected publication, LATE or OVERRUN is accepted.

[Acceptance receipt](phase4_bs_wide_coverage.json) binds native XML, all sixteen
collectors, sources, raw counters and original matching compiler provenance.
Fourteen checker tests reject wrong length/order/bits/words/verdict/clocks,
missing commands, boolean fields, changed sources/native metadata and overlapping
or contradictory coverage explanations.

| Exact full-unit original baseline review | Directions |
| --- | ---: |
| Original native inventory, unchanged | 7,426 |
| Original zero directions | 1,473 |
| Earlier combined observed original zeros | 1,091 |
| New additional wide-frame observations | 118 |
| Combined observed original zeros | 1,209 |
| Retained source explanations | 36 |
| Remaining unresolved original zeros | **228** |

Raw counters and denominators remain unchanged. No component observations are
transferred to chip wildcard groups. Whole functional/matrix closure and Phase 4
remain open. Raw evidence stays ignored under `build/phase4-bs-wide/`.

```sh
source .venv/bin/activate
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_bs_wide_coverage.py
```

The separate functional workflow reproduces the native test on both simulators.
Its pinned-tool results remain separate from this local original-matching
coverage comparison. No physical timing, silicon or complete BITSYNC-conformance
claim follows.
