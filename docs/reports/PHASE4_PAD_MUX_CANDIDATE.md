# Unadopted pad-owner mux timing fallback

RX-only official48714772345 fails two OD-config-to-fabric setup paths through
pad feedback selection. The combined RX/BITSYNC run48824673378 is still active;
its hardware and physical settings are untouched.

A scratch candidate expresses each pad as ORs of qualified owner contributions,
preserving per-unit pin-A priority over pin-N. Owner equality permits at most
one contribution. Local combinational SAT proves exact pad value/OE equality
for NU=4 and all owner/selector/level/enable combinations, including unattached
selectors, invalid owners and A/N collisions. Removing A priority produces an
actual failing SAT witness. Common unchanged owner-register write/reset logic
is outside this combinational cut; this is not a whole-chip proof.

[Source-bound receipt](phase4_pad_mux_candidate.json),
[unadopted patch](patches/pad_mux_owner_or.patch) and maintained runner
`scripts/formal_pad_mux_candidate.py` preserve the experiment. Raw sources/logs/
witnesses remain ignored under build/physical-pad-mux-candidate. Production RTL
is unchanged. No area, routing or timing improvement has been measured, and
this is not physically qualified or a Phase4 gate pass. Review the current
combined-source GDS result before deciding whether this fallback is needed.
Never loosen timing constraints or launch another GDS while that source runs.
