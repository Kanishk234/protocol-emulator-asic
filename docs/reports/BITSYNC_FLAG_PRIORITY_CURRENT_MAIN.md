# BITSYNC flag/abort priority — current-main review

Base: [6e0462ef](https://github.com/Kanishk234/protocol-emulator-asic/commit/6e0462ef638a9b71ce2654dbfc71efd7b75bc7e1).
This is a deliberately isolated draft review candidate, not Phase 5 qualification.
The one-line RTL correction is from Kanishk234's
[fb57d783](https://github.com/Kanishk234/protocol-emulator-asic/commit/fb57d7835bc378d3525916524442de9ea82a9c47).
The directed external-observable regression is ported unchanged from Aditya's
[9923e80](https://github.com/Kanishk234/protocol-emulator-asic/commit/9923e806da258d849a91944d9622436ff3a1140a).
No data-loss mitigation, performance experiment, or physical recipe is imported.

Under P27, a sample following a pending flag prefix must resolve either the
flag or abort. At STUFF_N=15, the saturating run counter can leave ordinary
stuffing due at that sample. Gating the ordinary stuffing decision with
`!f6` prioritizes the pending disposition. The frozen scoreboard compares
external NRZ data and emitted tokens, not the implementation's internal
predicate. Test settings are 7, 14 and 15, both word orders and both flag/abort,
with recovery into a valid subsequent frame.

## Fresh local evidence against current main

Icarus 14.0 devel (s20260301-1708-geb2f75a2a-dirty), cocotb 2.0.1,
seed 4194304, FULL=1, FRAC=8, normal interface detection and SIM_ASSERT:

| Case | Pass | Fail | Skip |
|---|---:|---:|---:|
| Exact main + unchanged new focused test, before RTL change | 8 | 4 | 0 |
| One-line candidate + unchanged focused test | 12 | 0 | 0 |
| Candidate, existing current-main full-module roster plus focused and wide controls | 126 | 0 | 0 |

Only the four max-width flag/abort cases fail on the exact-main baseline;
both smaller stuffing lengths are live controls.
Baseline and candidate sources differ only in the named RTL line for these
runs. The current-main full roster includes the existing RX phase-reset test;
it was retained when the new module was appended for FULL=1. Lean defaults and
explicit caller selections are unchanged. The native Windows replay mirrors
the pin Makefile's sources, interface defines, FULL/FRAC parameters, and test
modules using the local cocotb runner (not GNU Make); no test oracle was
modified. The original published branch's dual-simulator result is historical
only; no current-main Verilator pass is claimed. Verilator 5.049 baseline
compiled locally, but Windows Application Control blocked launch of the
generated executable (WinError 4551). No policy bypass was attempted.
Native Verilator execution and current formal/physical requalification remain
open.

Local receipts (SHA-256, unmodified raw XML retained outside Git):

- Source digest of ordered pin RTL + include bytes + pinlib + focused test,
  baseline: 1bc58b0ef6cae9b260730ea3bc2a1d9542d57c7a50db3f706d01c224f59450b1
- Candidate: d3c3361c20d4d53d65465c415736916dbd81f1129531c09a6da044ea980ef224
- Focused baseline XML: bceaf1b80c904477ce94e71cfbf627a81208060fe2b44c5be3d4335d2a88861d
- Focused candidate XML: cf45e0a95526258e5a3e78b1cef730a595f2a4cb5bcc71e3f217d61ce5dfe1ac
- Expanded candidate XML: 6eb627ff9711fbbcb49ffbff630ed439e21ef701e5a703d383ec7c59fe472184
- Blocked Verilator log: 1f7605d5783eb7462b5e45a81f21e3778e02550031c42cea222e0366e64ec85d

## Reproduce

From an activated project venv on the supported Linux flow, first run the new
test against current-main RTL (expect exactly four failures at STUFF_N=15),
then repeat against this candidate (all twelve should pass). Use a fresh
build directory for every source and simulator.

```bash
export COCOTB_RANDOM_SEED=4194304
make -C test_internal/pin FULL=1 SIM=icarus SIM_BUILD=sim_build/flag-i COCOTB_TEST_MODULES=test_pin_bs_flag_priority
make -C test_internal/pin FULL=1 SIM=verilator SIM_BUILD=sim_build/flag-v COCOTB_TEST_MODULES=test_pin_bs_flag_priority
```

For the full expanded run select
`test_pin_tx,test_pin_rx,test_pin_full,test_pin_bs,test_pin_bs_frame,test_pin_bs_tx,test_pin_bs_b3,test_pin_event_phase_reset,test_pin_bs_flag_priority,test_pin_bs_wide_frames`.
The new test enters the existing full default roster automatically.
Historical Phase 5 input hashes and signoff claims must remain unchanged:
this single RTL change invalidates any physical result tied to previous
source bytes. Fresh source-bound formal and physical checks are prerequisites
to any equivalent qualification claim.
