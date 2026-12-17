# BITSYNC pending flag/abort priority

Verified locally on public branch base [03c0692](https://github.com/Kanishk234/protocol-emulator-asic/commit/03c0692742b16f3568c515c38b95d18e46e74090), with only the RTL hunk from [fb57d783](https://github.com/Kanishk234/protocol-emulator-asic/commit/fb57d7835bc378d3525916524442de9ea82a9c47). Do not merge the rest of that branch on the strength of this result.

**Why:** P27 says the line sample after the pending flag prefix resolves either a flag or an abort. At the maximum supported stuffing length, 15, the run counter saturates. The original ordinary stuffing decision could remain due on that next sample, bypassing the flag/abort state update. Gating that decision with `!f6` gives pending flag/abort resolution priority. This does not change ordinary stuffing, bit width, protocol profiles, or defaults.

**Oracle:** Freeze the P27-derived external NRZ words and token scoreboard before applying the hunk. Exercise lengths 7, 14 and 15, both word orders, and flagged close or abort followed by a valid frame. For abort, the last payload bit is still held back; require exactly two complete payload words, the exact abort marker, no output during another 64 samples, and three correct words plus the verdict from the subsequent frame. The test observes emitted tokens, not internal RTL predicates. The genuine reverse-patch copy restores the byte-for-byte baseline.

| Exact local check | Icarus 12.0 | Verilator 5.049 |
|---|---:|---:|
| Baseline, new focused vectors | 8 pass, 4 fail | 8 pass, 4 fail |
| Isolated patch, full maintained pin + wide FRAME/SETN + new focused vectors | 80 pass | 80 pass |
| Reverse patch, new focused vectors | 8 pass, 4 fail | 8 pass, 4 fail |
| Candidate, normal full selector (includes 12 new cases) | 72 pass | 72 pass |
| Candidate, normal lean selector | 60 pass | 60 pass |

No skips. The same four max-width cases fail before and after reversal; lengths 7 and 14 are live passing controls. Cocotb 2.0.1, seed 4194304. No existing expectation changed. The full and lean selectors use the existing entry point; explicit module selections are unchanged.

Reproduce from an active project venv with a fresh build directory for each simulator and source variant:

```bash
export COCOTB_RANDOM_SEED=4194304
make -C test_internal/pin FULL=1 SIM=icarus COCOTB_TEST_MODULES=test_pin_bs_flag_priority
make -C test_internal/pin FULL=1 SIM=verilator SIM_BUILD=sim_build/flag-vl COCOTB_TEST_MODULES=test_pin_bs_flag_priority
```

Run without the explicit module selection for the normal suite. For the expanded full run, select
`test_pin_tx,test_pin_rx,test_pin_full,test_pin_bs,test_pin_bs_frame,test_pin_bs_tx,test_pin_bs_b3,test_pin_bs_wide_frames,test_pin_bs_flag_priority`.

Scope: the named digital pin-unit runs only. No fresh chip timing, gate-level netlist, physical qualification, or hosted result is claimed. The historical BITSYNC status-loss issue is separate.
