# Combined-fix100M-clock refresh

Cloud [48866091242](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48866091242)
at7c75db9e completes20 distinct seeded five-million-clock shards: **100 million
compared RTL/model clocks, zero divergences**. Independent reaggregation checks
each actual XML/log/receipt, exact case/seed/count, no failures/skips, distinct
shards and identical source/tool identities. The aggregate matches cloud output.
All campaign input hashes also match the current combined-fix worktree.

[Aggregate](phase4_fixed_lockstep_100m_48866091242.json) and
[independent review](phase4_fixed_lockstep_review_48866091242.json) bind this
refresh to the actual RX/BITSYNC fixes. Earlier100M results retain historical
source scope; they are not relabelled. This closes the fixed-candidate refresh
needed for the already-checked lockstep exit item, not an additional fourth
Phase4 gate. These are20 RX-priority workloads, not one uninterrupted100M trace,
random-program verification, coverage closure or whole-chip proof.
Do not repeat the campaign unless its bound inputs change.
