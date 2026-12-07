# Chip lean constant review

The checked chip wiring establishes that the exact lean cfg/unit/TX aggregate
groups use FULL=0, the core configuration mask, disabled cached carrier/BITSYNC
flags and the explicit no-BITSYNC branch. Matching source-derived constants
account for **695** additional still-zero chip-group directions. These are
source explanations, not new exercised hits or a new formal theorem.

| Original chip zero-direction accounting | Count |
|---|---:|
| Directly observed pin/lane configuration union | 1,015 |
| Separate aggregate disabled-state proof explanations | 94 |
| New exact source constant explanations | 695 |
| Still unreviewed | 1,996 |
| Original zeros, unchanged | 3,800 |

The 695 comprise 524 masked optional-field directions, 99 disabled feature
expressions, 62 explicit no-BITSYNC outputs and ten disabled cached-feature
directions. The existing lean component source review supplies candidate
expressions; actual chip mask/cache/parameter wiring is checked separately.
All counter metadata must match, including source file/line/column, signal and
direction. Only the exact chip FULL=0 cfg/unit/TX groups are eligible. One
explicit unit page alias accounts for reordered parameter suffixes between
independent compilations; no general page normalization is allowed. Full U0,
unrelated hierarchies, different source positions and unknown pages are excluded.

Each native wildcard record is counted once. No per-instance multiplier or
transfer of exercised component coverage is applied. Any observed direction in
the original or either directed chip run contradicting a proposed constant
causes rejection. Source constants and the earlier 94 proof-state explanations
cannot overlap. The native inventory stays 26,312 directions; all raw counters
and denominators remain unchanged.

The [receipt](phase4_chip_lean_constant_review.json) binds current chip/native
sources, exact existing raw evidence, prior direct-chip review, lean source
review and disabled-state proof. Eighteen checker tests cover wrong full/page/
hierarchy/source-position/direction mappings, observations contradicting zero,
double credit, changed IDs and native wiring. This is coverage review, not full
functional-matrix acceptance. Both coverage and Phase 4 remain open.
