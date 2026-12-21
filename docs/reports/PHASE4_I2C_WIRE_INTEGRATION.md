# Phase 4 I2C wire and native integration

The local combined tree starts at partner revision
`16812858f3c539436e159db6711be43c440a0322` and uses the qualified
hardware and firmware from main `0a8192f5`. It preserves the Tiny
Tapeout workflows and the qualification from official run 49947863209.

| Scope | Local result |
| --- | --- |
| Initialized read with arbitrary holds from START onward | 41 assertions over 512 assignments at [65/60](phase4_i2c_wire_native_offer_65_60.json), [37/13](phase4_i2c_wire_native_offer_37_13.json), and [25/25](phase4_i2c_wire_native_offer_25_25.json). The correct successor DATA is offered at U0 by clock 12 after raw controller ACK rise and remains valid through take. |
| Warm write, reload, read, and STOP | [57 assertions over 256 assignments at all three profiles](phase4_i2c_native_warm_pause_closure.json), with arbitrary holds throughout the fixture. |
| Partial warm read followed by STOP | 65 assertions over 4,096 assignments at [65/60](phase4_i2c_native_recovery_pause_65_60.json), [37/13](phase4_i2c_native_recovery_pause_37_13.json), and [25/25](phase4_i2c_native_recovery_pause_25_25.json). |
| Partial warm read followed by direct repeated START | 65 assertions over 4,096 assignments at [65/60](phase4_i2c_native_recovery_restart_65_60.json), [37/13](phase4_i2c_native_recovery_restart_37_13.json), and [25/25](phase4_i2c_native_recovery_restart_25_25.json). |
| Repeated warm transactions | [59 assertions over 256 assignments](phase4_i2c_native_warm_repeat.json) at 37/13 with persistent lane and SRAM state, plus independent replay. |

The [wire audit](phase4_i2c_wire_receipt_audit.json) checks current
source hashes and compiler clock windows. The [partner artifact
review](phase4_l5b_native_ci_16812858.json) binds the standalone proof
jobs to that exact partner revision. The native interface report
records the guard, SRAM and queue premises.

L5b remains open pending formal CI and evidence review on the combined
remote revision. The older broader formal run 50729926675 stopped at
the 180-second guard solver budget. Its guard configuration and source
snapshot match the completed local pass byte for byte.
