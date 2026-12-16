# Development branch status

Snapshot: December 15, 2026 (Central time). The source reviewed here is
[`0657108`](https://github.com/Kanishk234/protocol-emulator-asic/commit/0657108739ddb26fe82b0d3f43cb4f6973b1e335)
on `tripwire-aditya`. Team [`main`](https://github.com/Kanishk234/protocol-emulator-asic/commit/8d2a95c3ae624690077c06562ee2ba42d78a7b0b)
was `8d2a95c3`, an exact ancestor. This is a development checkpoint, not an
RTL freeze or physical qualification.

| Evidence | What it establishes |
| --- | --- |
| [Pinned verification kit](../test_internal/verification_kit/README.md) | Runnable reference replay, with fixed inputs and scoped results. It does not silently accept changed sources. |
| [Hosted current digital run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49726969187) | Both Icarus and Verilator passed the directed branch matrix at `0657108`. [CI guide](reports/CURRENT_DIGITAL_CI.md) explains the roster and receipts. |
| [Bounded correctness](reports/DATA_LOSS_CORRECTNESS_GATE.md) and [UART service](reports/P1_UART_BOUNDED_HOST_SERVICE.md) | The opt-in UART regression passed locally on both simulators: 1,024/1,024 bytes at the tested conditions, 121/128 peak occupancy, and actual loss reported in deliberately overloaded cases. The hosted matrix does not select this test. P2/U1 and P6/U0 also passed on one elaboration using separate firmware replays. |
| [Branch audit and full issue checklist](reports/BRANCH_AUDIT_20261215.md) | All 25 remote heads at the snapshot, six original verification findings, later data-loss work, and outstanding checks. |
| [Physical baseline](BASELINE.md) | Older, source-bound routed evidence; not a qualification of this branch or a changed P2/P6 profile. |

## Current limits

- The UART ring absorbs bounded stalls; it cannot replace timely host service.
  Required consumers and best-effort taps have different delivery contracts.
- P2 and P6 are optional RTL selectors, both off in the production wrapper.
  The validated experimental split was P2 on U1 and P6 on U0. The stock rolling
  UART firmware uses U0, so verify the actual firmware mapping before making a
  default change. The two options do not enable together on one unit.
- P4 intentional reset/abort discard and P5 the deliberate omitted-store
  negative are not outstanding observed RTL defects. The P7 receive-phase fix
  is already published.
- The narrower branch matrix is green. The broader [formal](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49724107300)
  and [qualified-input audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49724107250)
  on the preceding design-equivalent `51b77d3` rejected changed proof or physical
  inputs. This is not a solver counterexample or permission to refresh hashes
  without fresh evidence.

## Next work, in order

1. **Reproduce BITSYNC flag priority on this source.** The separate
   [pending-flag change](https://github.com/Kanishk234/protocol-emulator-asic/commit/fb57d7835bc378d3525916524442de9ea82a9c47)
   is absent here. Use its directed and formal controls to compare the unchanged
   baseline and isolated candidate before recommending adoption. Do not merge
   the whole branch or duplicate P7.
2. **Name the firmware configuration, then measure the bottleneck.** Keep stock
   as the control. Compare identical traffic with 48- and 64-word host service.
   Separate wire-to-SRAM time, batch dwell, host read/release and direct pin
   reaction. Record goodput, latency tails, high-water occupancy, actual SRAM
   traffic, scheduler delay and detectable overload. Keep expected recurring
   behavior independent of measured performance.
3. **Change one bottleneck and reverify.** Reconsider defaults only after the
   intended unit mapping and actual firmware pass with the options enabled.
   Hold physical signoff, phase closure and the full release flow for the
   selected revision. [Phase 4 gates](design/phases/PHASE4_STRETCH_AND_FREEZE.md)
   are unchanged.
