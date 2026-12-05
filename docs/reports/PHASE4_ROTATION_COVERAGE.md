# Native SRAM requester coverage

All eight active/idle combinations of lane 0, lane 1 and host SRAM demand are
observed under both Icarus and Verilator. All four rotation slots are sampled.
Every sampled native grant and the SRAM mux enable match the current slot.
Evidence: [source-bound receipt](phase4_rotation_coverage.json).

The test loads looping routines through the real SPI host port, starts/stops
lanes through RUN and issues real host SRAM reads. It observes each lane's
ungated fetch/data-access demand and the host's pending request. It does not
force internal request signals. Granted enables alone cannot represent the
coverage domain because rotation deliberately permits only one grant at a time.

The first stimulus missed the all-three-demand bin. Varying the host-read phase
reached it; no hardware or assertion change was needed. The native output checks
remained enabled throughout. Fixed-rotation formal proofs remain separate
unbounded evidence; these tests supply concrete requester-combination coverage.

```sh
source .venv/bin/activate
export TRIPWIRE_ROTATION_RESULT="$PWD/build/rotation.json"
make -C test_internal/chip SIM=icarus COCOTB_TEST_MODULES=test_rotation_coverage
```

The separate functional workflow includes both simulator variants. This closes
the rotation covergroup, not the combined Phase 4 coverage exit item.
