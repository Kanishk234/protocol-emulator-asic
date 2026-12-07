# RX event-reset fix: qualification candidate

The qualified RTL violates P8/P38 when EV_RESET and a non-completing sample
coincide while two-phase RX framing is in phase 1. Word/count/taint use the
reset base, but the stored phase stays at 1. A later sample can therefore use
the wrong word length and miss or prematurely publish a DATA word.

The fix adds `fph <= fph_b` to the existing non-completing sample branch. Without
an event reset, this is a self-assignment. With an event reset, it preserves
phase 0 for the next sample. It adds no state register, instruction or protocol
block. Placed area and timing must be measured; a small source diff is not a
physical-equivalence claim. See decision D-205.

## Validation

The [review receipt](phase4_rx_event_phase_reset_review.json) distinguishes the
old qualified source, the exact candidate bytes and the test/harness inputs.
It does not replace the physical qualification manifest.

- The old RTL fails all 33 directed lean-Icarus cases through synchronized native pin inputs.
  These are assertion failures with the expected missing/wrong DATA, not compile
  errors. The original clock-46 reproducer is retained.
- Candidate full/lean units pass 93/93 cases on both Icarus and Verilator:
  the existing 60-case suite plus 33 regression cases. The matrix varies both
  bit orders, four unequal first/second lengths, and both event/sample edges.
- The candidate's native framing-bound proof passes unbounded ABC PDR,
  both full-width DATA covers and both deliberate fault controls. Its scope is
  framing count/word bounds under the stated reset/configuration premises,
  not complete protocol semantics.
- Exact-top strict Verilator lint passes. The default pin-suite entry point
  includes the new regression; the separate formal workflow runs the native
  bounds proof. Official template workflow files are unchanged.
- Full-chip Verilator passes all 25 L3 protocol/EEPROM showcase cases, with
  sigrok available and decoding enabled. This is native RTL simulation, not
  routed-netlist or SDF evidence.

## Main versus this branch

`fix/rx-event-phase-reset` is a qualification candidate. The original main
baseline and its physical manifest remain historical evidence. The fixed
source has not inherited the old +0.359268 ns setup reserve or hold measurements.
Do not relabel an old receipt as a run on the fix.

The strict frozen-input audit is expected to reject the candidate's changed
`src/trw_pin_rx.v` until new qualification evidence is accepted. The audit has
not been weakened or taught to treat an unqualified candidate as qualified.
Other source-bound receipts must also be refreshed or explicitly reviewed for
the new source before main adoption; a hash mismatch is not evidence of a new
functional failure, and must not be bypassed.

The default I2C program's stable-B event qualification excludes the reproduced
linked-clock coincidence. This does not establish that every programmable RX
configuration is unaffected. Fixing the general primitive remains required.

## Reproduce

On this branch, using the project venv and the pinned OSS CAD Suite:

```sh
scripts/setup_venv.sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
make -C test_internal/pin SIM=icarus FULL=0
make -C test_internal/pin SIM=icarus FULL=1
make -C test_internal/pin SIM=verilator FULL=0
make -C test_internal/pin SIM=verilator FULL=1
python scripts/formal_rx_frame_bounds.py
```

Use distinct build/result paths for concurrent runs. The original failure can
be reproduced on qualified source `5f61c59e` with the expanded test module and
`COCOTB_TEST_MODULES=test_pin_event_phase_reset`; preserve the expanded module
in a separate checkout rather than changing qualified main's default suite.

## Next gates

Run the unchanged official GDS workflow on the candidate, inspect extracted
setup/hold and required violations, then replay the affected protocols on its
exact routed netlist. Only complete evidence may update qualification. Continue
the I2C program proofs and remaining coverage/matrix review alongside that work.
No Phase 4 exit box is closed by this candidate validation alone.

Reaction/isolation now run in an independent project formal job, so unfinished
I2C composition cannot prevent their evidence from being collected. The RX
change also requires a fresh source-bound 100-million-clock campaign. Historical
checks remain evidence for the old source, not automatic passes on this branch.
The prior campaign took about 4h18m; it can run alongside physical qualification.

Fresh local reaction/isolation runs also pass on the candidate source, including
their original bounded/unbounded checks, covers and actual counterexamples.
Their source-bound receipts are embedded in the review. The complete prior
gate acceptance still requires checking the remaining dependency bindings and
new CI; the old accepted receipt has not been rewritten.
