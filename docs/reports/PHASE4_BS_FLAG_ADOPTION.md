# Adopt confirmed BITSYNC flag correction

Branch `fix/bs-flag-current` adds `!f6` to the generic stuffing decision.
The pending flag/abort decision must resolve before another stuffing decision.
The restored P27 regression fails STUFF_N=15 in both orders on unfixed current
sources; 7/14 cases pass. This implements the existing contract.

Fresh adopted-source suites pass 78 full-unit and 72 lean-unit tests on both
Icarus and OSS CAD Suite Verilator (300 passing function results). Six flag
width/order cases run only on the full build. All742 helper tests pass.
[The source/log receipt](phase4_bs_flag_adoption.json) preserves exact scope.
The adopted RTL matches the previously isolated candidate exactly, whose
[component proof](PHASE4_BS_FLAG_CANDIDATE_CURRENT.md) passes safety, covers and
actual original-decision/bad-reset controls. Own formal CI now reruns that
proof directly against `src/` and retains all output.

This is the only hardware delta from RX-only official48714772345. It is a
required functional fix; it is not claimed to repair that run's OD-to-fabric
setup failure. Fresh official cloud GDS must measure the combined source.
No frozen physical configuration, SDC, official job or signoff policy changes.
No physical qualification or additional Phase4 gate is claimed. Full-source
proof chains need genuine refresh; historical receipts are not relabelled.
