# I2C first-address driver monitor

The first-address draft permits arbitrary pauses in every raw bus phase.
Its phase-age counter saturates at three during a final address-bit high
phase, while response age continues counting after that bit's rising edge.
Their correct relationship before byte completion is
`age == min(response_age, 3)`. The previous equality fails for an allowed pause.

A separate monitor-only proof extracts the exact driver fragment, keeps
advance and address symbolic, and proves the corrected relationship with
unbounded ABC PDR (0.524 seconds). Both paused/completed endpoint covers pass
at steps 121/122 (27.183 seconds). The old equality produces a reset-reachable
BMC FAIL/VCD at step 119 (3.994 seconds). The
[source-bound receipt](phase4_i2c_driver_monitor.json) binds the extracted
fragment, helper sources, proof logs and witnesses. The recorded full-harness
hash is provenance; only the extracted fragment is this theorem's input.

The maintained first-address draft now uses the proved monitor relationship.
Its ACK command deadline remains nine observer clocks. This proves the driver
helper, not any native chip behavior or first-address delivery. No compiler
composition flag or Phase 4 gate is closed. Run
`python scripts/formal_i2c_driver_monitor.py` in the project venv with the pinned
CAD Suite appended to PATH. Raw evidence stays in
`build/formal_i2c_driver_monitor/`; the separate formal workflow includes it.
