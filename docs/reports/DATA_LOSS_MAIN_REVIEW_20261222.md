# Data-loss reliability — fresh main review candidate (2026-12-22)

This is a **draft review**, not qualification, a tapeout result, or a request to
merge. Base: 6e0462ef638a9b71ce2654dbfc71efd7b75bc7e1 (Phase 5 main).
Ported only reviewed data-loss work, preserving the new main history,
including banked C-pad selection, linked TX handoff, and existing I2C
verification. The branch does not carry BITSYNC changes or latency work.
Historical measured results in the earlier reports are pinned to their old
sources and must not be transferred to this candidate.

## Scope, behavior and review questions

| Issue | Proposed review / disposition |
| --- | --- |
| P1 | Optional rolling UART SRAM capture (128 words), store-before-publish, explicit overrun, confirmed release; host SDK and bounded replay tests. Contract covers stated arrival/service envelope, not arbitrary host stalls. |
| P2 | Optional selected-unit extra registered RX slot and ready-aware host retry. Default slot unchanged. Full selected-unit buffer can still reject. |
| P3 | Required-reader declaration and compiler guard (existing blocking delivery), with best-effort observers and explicit tap drops. Does not certify producer admission or reader service. |
| P4 | Intentional reset/abort flush; fresh guarded I2C traffic after reset must recover. Not a feature providing retention across reset. |
| P5 | Independent initialized SRAM readback catches a deliberately omitted firmware STORE despite apparent completion. This is a negative control, not a normal-operation defect. |
| P6 | A qualified-event linked TX fence is experimental and default off. Guarded existing I2C firmware is an alternative, not a guarantee for arbitrary delayed replies. Select a different unit from P2. |
| P7 | Main already contains the identical framing phase fix (f26fb1b) and a regression (b8f54cb). This PR only adds the complementary cross-width/occupied-event test matrix; no duplicated RTL hunk. |

Retained main's maintained default regression roster. No workflow trigger
changes, frozen manifest edits or qualification pin changes. The 75bed55
formal mutation targeting change keeps the default producer mutation scoped
to its unique arm; expanded formal results are not yet claimed. The old
P4/P5 chip fixtures were moved from the historical verification-kit
into the opt-in chip suite without changing assertions; the chip harness
rather than a routed netlist is used in the fresh replay.

## Fresh local review evidence

Windows Icarus 14.0 (devel), Cocotb 2.0.1, Python 3.12, seed 4194304, with exact
candidate source and the installed local toolchain. No paid or hosted run
was used to produce this report. No actual silicon measurement.

- Focused Python host/rolling/compiler/guarded-image/SPI schedule tests:
  **63/63 pass**. Initial 3 subprocess failures were Unicode console
  encoding errors, fixed by setting subprocess environment PYTHONUTF8=1
  and PYTHONIOENCODING=utf-8; no code/assertions changed for this rerun.
- Pin P2 enabled and disabled: **2/2 each** (additional slot absorbs
  directed collision; full buffer still rejects).
- Pin P6 enabled: **1/1**, lost delimiter stays fenced until fresh admitted
  boundary; explicit overrun maintained.
- Pin P7 and main regression: **15/15 both FULL=0 and FULL=1**.
- Channel P3 / current default channel suite **9/9**, host suite **8/8**.
- P1 rolling capture (wrap, explicit full/invalid release, cursor exhaustion,
  quiet reset/new epoch) **4/4**.
- P4/P5: independent guarded I2C reset recovery and positive and deliberately
  omitted STORE controls **3/3**. The negative test detected unchanged SRAM
  after the apparent completion; it did not mark corruption as valid.
- P2/P6 combined build, selected U1 and U0 respectively: **2/2** (separate
  sequential firmware scenarios); no simultaneous-workload claim. P2
  offered at same host-take edge 1177, publishes 1178, flags 0; P6 paired
  legacy+guarded address/write STOP replays recover.
- Stock-control run (P2/P6 selectors both -1): **2/2**. Directed same-edge
  rejection and sticky overrun reproduced, plus stale-low traditional I2C
  address/write STOP gap with stock firmware; guarded firmware replays pass.
- Total 63/63 completed Icarus tests; longer bounded UART suite is pending.
  Its first matched 208-frame arms delivered 208/208 at gap 13 and
  recorded 15 deliberate rejects at gap 14; no full-suite result claimed.
- Generated output check and unique formal mutation-anchor inspection pass.
  This is not execution of the formal proof.

## Remaining gates before main merge

- Repository input audit fails with **Changed qualified physical input:
  src/trw_chan_prod.v**. This is appropriate for changed RTL, even with
  default-disabled experimental features; do not restamp old physical
  manifests, weaken source-binding, or transfer old physical signoff.
- Independent Verilator and decoder/full Linux regressions, exact-source
  formal including default/optional profile obligations, model agreement,
  broader rate/contended mixed traffic, and source-bound physical timing
  and gate-level qualification remain open. The previous branch's
  historical dual-simulator and scoped formal evidence is reference only.
- Explicitly choose P2/P6 production mapping and supported profiles after
  review. Default -1/-1 preserved; do not activate both on one unit.
- Keep latency optimization and BITSYNC changes in separate reviews.

## Reproduction (local, explicit tests)

Use a clean build/output directory per simulator and parameter choice.
See the individual reports for detailed workload contracts.

    PYTHONUTF8=1 python -m pytest -q tools/host/tests/test_host.py tools/host/tests/test_rolling_core.py tools/tripc/tests/test_required_delivery.py scripts/ci/test_guarded_i2c_image.py scripts/ci/test_spi_service_schedule.py
    python tools/gen/gen.py --check
    make -C test_internal/chan SIM=icarus COCOTB_TEST_MODULES=test_chan,test_required_delivery
    make -C test_internal/host SIM=icarus
    make -C test_internal/pin SIM=icarus FULL=1 EXTRA_SLOT=1 COCOTB_TEST_MODULES=test_pin_rx_extra_slot
    make -C test_internal/pin SIM=icarus FULL=1 RX_EVENT_TX_FENCE=1 COCOTB_TEST_MODULES=test_p6_event_fence
    make -C test_internal/pin SIM=icarus FULL=1 COCOTB_TEST_MODULES=test_pin_event_phase_matrix,test_pin_event_phase_reset
    make -C test_internal/chip SIM=icarus RX_EXTRA_SLOT_UNIT=1 RX_EVENT_FENCE_UNIT=0 COCOTB_TEST_MODULES=test_rx_extra_slot,test_p6_event_fence
    make -C test_internal/chip SIM=icarus COCOTB_TEST_MODULES=test_uart_rolling_capture,test_data_loss_i2c_recovery,test_data_loss_sram_return
    make -C test_internal/chip SIM=icarus COCOTB_TEST_MODULES=test_uart_ring_service

Repeat pin default/full and selected off cases in fresh build directories.
Replace SIM with verilator for independent backend, and run official
qualification on separately accepted configuration. No assertion may be
weakened in response to a failing control.
