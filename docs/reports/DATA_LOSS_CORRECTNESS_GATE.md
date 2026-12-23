# Data-loss correctness before performance

Scope: published development branch `51b77d33440d161c9a25f9fdc782849ce15c3aae`,
RTL simulation and ordered host delivery. No changes to production defaults.
The [published digital CI](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49724107329)
passed on Icarus and Verilator.

| Issue | Correctness contract |
| --- | --- |
| P1: rolling UART | Deliver every offered frame once, in order, inside the tested arrival and host-service envelope. Surface a sticky fault on overrun; do not claim a stall can be absorbed indefinitely. The existing SDK's fixed 48-word host setting is opt-in. |
| P2: same-edge RX admission | The extra registered slot absorbs the exercised UART collision on a selected unit, not unlimited ingress. Stock production does not select it. |
| P3: slow reader | Declared required consumers are not best-effort taps. Debug taps may miss updates; their drop accounting is not source admission. |
| P4: reset/abort | Partial work intentionally discarded. Cross-reset delivery is outside the contract. |
| P5: false completion | An independently checked deliberate missing-write fault must be detected; it is not normal device behavior. |
| P6: stale linked reply | The optional local fence protects its supported one-unit linked profile. The stock guarded I2C profile is a firmware alternative with separate lane/unit/pad resource requirements. Stock RTL does not select the one-unit fence. |
| P7: stale framing phase | Published RX correction preserves reset phase in the reproduced event/sample case. |

## Combined configuration

The production wrapper instantiates `trw_chip` with its defaults. It leaves
the P2 and P6 selectors at `-1` (off). In the combined experimental build,
select P2 on U1 and P6 on U0. Do not select both features on the same unit:
P2 takes precedence and the fence is disabled there.

The selector test reads back the elaborated chip configuration. The directed
P2 UART collision and P6 I2C recovery execute their separate firmware images
sequentially against that one elaboration. This establishes compatibility for
those two cases, not simultaneous UART/I2C traffic or full-profile adoption.
No production or physical evidence is promoted from these tests.

P1 setup, fault controls and reproduction commands are in
[the bounded-service report](P1_UART_BOUNDED_HOST_SERVICE.md).
Performance work can now compare latency, transaction overhead and service
margin without weakening the correctness or overrun oracles.

Both Icarus 12.0 and Verilator 5.049 passed all three combined-build cases
with Cocotb 2.0.1, seed 4194304, and byte-identical protocol result rows.
Both simulators recorded the P2 second offer at the same edge as the host
take, a publication one clock later and no overrun. The paired I2C test
recovered after the exercised address/write STOP sequences with four ordered
bytes, final ACK, and no stale low in both the fenced and guarded firmware
profiles (four scenario evaluations per simulator).
