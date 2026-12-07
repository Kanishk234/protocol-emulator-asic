# Corrected RX: official green, strict electrical acceptance open

Official [GDS 47890149285](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47890149285)
passes hardening, precheck, viewer and gate-level tests on
`b5909a0157f89657ae3877242b12af0d1715128a`, branch
`fix/rx-event-phase-reset`. Hardening took2 h 11 min 45 s. Every current physical
input matches its published Git object; available submission source files
also match. The official jobs and physical configuration were unchanged.

The [read-only timing audit 47935229367](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47935229367)
does **not** pass our stricter electrical gate. Its only failures are the
maximum-capacitance counts, one in each corner on the same SRAM output.
The [review receipt](phase4_rx_official_review.json) records both outcomes.

| Corner | Actual functional setup reserve | Hold slack | SRAM A_DOUT15 capacitance / limit |
|---|---:|---:|---:|
| Fast | +12.034873ns | +0.146058 ns | 0.067248 / 0.064000 pF |
| Slow | +0.943080 ns | +0.682790ns | 0.066838 / 0.064000 pF |
| Typical | +8.029238ns | +0.333403ns | 0.067021 / 0.064000 pF |

Aggregate setup WS is clamped to0ns; it is not the positive functional reserve
shown above. Setup/hold violation counts, slew/fanout, final route DRC,
KLayout DRC, antenna and LVS counts are0. Capacitance count is1. The historical
main47246278170 had capacitance0, so this is a regression, not an accepted
SRAM exception. Do not weaken the audit or describe all electrical checks as clean.

Tracing the native step metrics shows capacitance0 after CTS, global-route
repair, final pre-routing STA and routing. It first becomes1 at extracted
post-route STA. Thus a green screen did not establish extracted load headroom.
The pinned engine's `GRT_DESIGN_REPAIR_MAX_CAP_PCT` is10 by default; a separate
40-percent repair-margin experiment is proposed in D-207. It is not adopted,
and its extra buffers, area and setup/hold effects remain unmeasured.

The [broader exact-netlist replay 47935235035](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47935235035)
now passes all five groups and the final aggregate: 28 selected cases, zero
failures or selected skips. Independent recomputation matches CI; the exact
official netlist hash and every current replay software input match. See
[the accepted receipt](phase4_rx_netlist_replay_47935235035.json).
The complementary 22-protocol serial/pulse/debug/frame replay is running in
[47946064978](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47946064978).
These are functional netlist simulations without SDF, not new timing signoff.

A separate STUFF_N=15 flag-framing bug was found during coverage work; D-206's
candidate changes BITSYNC and is absent from this GDS. That fix requires its
own source-bound verification and physical qualification. Keep both defects
visible while selecting the next revision; this report does not mark freeze,
Phase 4 completion or a zero-electrical pass.
