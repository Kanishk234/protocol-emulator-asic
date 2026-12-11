# RX event/sample phase reset — December 10, 2026

The candidate branch `fix/rx-phase-reset-current` fixes the confirmed P8/P38
framing defect with one assignment: the non-completing sample branch now
stores `fph_b`. A concurrent EV_RESET therefore persists phase zero before
subsequent samples select their word length. No physical configuration,
timing constraint, encoding or firmware changed.

Current-source native pin regressions pass 72 test functions on each of
Icarus FULL=0/1 and Verilator FULL=0/1: 288 passing results, zero failures or
skips. Full-only functions may return early in lean runs. The event/sample
regression contributes twelve cases per run: both bit orders, primary lengths
2/8/16 and secondary lengths 1/5. Removing only the fix from a fresh copy of
the current sources causes twelve actual assertion failures on full Icarus.
The regression is now part of the default pin suite, which our unit workflow
runs under both simulators and parameter sets.

The native RX producer proof also passes with its five deliberate mutations
rejected. The additional unbounded ABC PDR framing proof passes, both bit-order
full-width covers pass, and wrong-reset/length17 controls produce FAIL/VCD.
Its configuration is symbolic but must remain stable outside the declared
reset/restart clearing edges. This is a component theorem under that premise,
not a proof of arbitrary live configuration delivery or the whole chip.
Our separate formal workflow now runs this framing check and retains its raw
artifacts.

Source and artifact hashes, proof results and limitations are recorded in
[native regression acceptance](phase4_rx_event_phase_reset.json),
[framing proof](phase4_rx_frame_bounds.json) and
[native RX producer proof](phase4_rx_native_result.json).

Official GDS 48423713607 is the earlier, unfixed physical baseline. The changed
RX source requires a fresh unchanged official flow, exact-netlist protocol and
showcase replay, and extracted timing audit. The strict physical manifest is
deliberately retained; it must reject this candidate until those checks pass.
No Phase 4 checklist item closes from this fix alone.
