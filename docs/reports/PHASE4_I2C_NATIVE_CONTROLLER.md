# Unbounded native cold first-controller integration

Cloud [48943045199](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48943045199)
on903161e2 passes unbounded SMT induction, both ACK/NACK covers, the reset
BMC diagnostic and two actual fault controls. The independent
[acceptance receipt](phase4_i2c_native_controller_acceptance_48943045199.json)
checks all four stage/source identities, actual logs/status/config/snapshots/VCDs,
regenerates the current native graph exactly and independently decodes both
covers: seven SRAM returns, real routine completion and actual L1 ACK->M_ADVANCE
or NACK->M_IDLE consumption. Controls change only the native SRAM return or
actual L1 admission port and produce real FAIL/VCD; unrelated sources are equal.

This directly connects compiled L1 and literal SRAM to actual L0, full fabric,
native U0 RX/TX, two-flop synchronization, guard and native pad-owner mux.
No memory reply or take is supplied. Safety retains symbolic address/controller
choice and arbitrary admissible pauses; covers fix only the matching A1 address
and admissible advance schedule. It strengthens the prior five-bank conditional
composition with an accepted monolithic native graph for this cold prefix.

Scope remains cold START/address/ACK/first FF/controller ACK or NACK received by
L1, initial FF/read-only SRAM, static configuration/owners, no accepted-transfer
reset and the original digital phase/setup/guard assumptions. It does not prove
second/later bytes, STOP, writes, warm/repeated/error-recovery, unrestricted
clock rates or complete I2C/compiler/L5b acceptance. The complete two-byte/STOP
result is [separate bounded evidence](PHASE4_I2C_READ_TRANSACTION.md).
RX-only research source is explicit; this is not silently transferred to the
qualified changed-BITSYNC branch. Phase4 stays3/9.

Reproduce this historical RX-only acceptance from checkpoint1553d1f5 and the
four downloaded artifacts, without another solver. The verifier correctly
rejects this old input set on the changed-BS worktree:

```sh
source .venv/bin/activate
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_i2c_native_controller_accept.py \
  --run 48943045199 --output build/native-controller-acceptance.json
```
