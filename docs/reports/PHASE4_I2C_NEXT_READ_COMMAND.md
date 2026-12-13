# Actual next cached read command

New native graph follows controller ACK through compiled L1's next cached FF
publication, full fabric/L0 consumption, OR/LEN8 formatting and actual U0 TX
command acceptance. It keeps native L1/L0/pin units running after the first
controller endpoint and continues one-clock SRAM service. Earlier first-wire
checks retain their original endpoint scope. The master pauses after its first
ACK; no second wire byte or unrestricted throughput is claimed.

The proposed obligation is at most8 observer clocks from actual L1 ACK take to
TX command acceptance. Actual native reply/L0 input/TX command words are saved
for independent decoding. Blocked L0 reply and flipped L0 reply-bit controls
must produce actual FAIL/VCD. Cloud48897170000 atcdb95014 passes its cover,
fixed250-clock diagnostic and controls, but induction ERROR starts the second
completion flag before the first transfer; no unbounded acceptance. Added
asserted completion history and retained controller-receive observation for the
fresh run48907155515 at95998c56. Raw old attempt remains source-bound.

First-controller native monolithic induction also retains an invented
ADVANCE6/RB1 pre-CALL history in48897169922. Added actual pre-CALL initial
register/flag/RPC/pipeline assertions; the conditional first-controller result
is separately supported by [five-bank composition](PHASE4_I2C_CONTROLLER_COMPOSITION.md).
No assumption, original oracle, firmware, RTL or physical setting changes.
Later data bits/warm/write/recovery and whole L5b remain distinct work.

Latest48907155515: covers and both controls pass, but the reset diagnostic and
induction fail at the new pre-CALL pipeline assertion. At reset-reachable step123,
state6 has pipeline0x88: the prior address slot still reserves O0. Excluding that
reservation is incorrect. Permit only this reservation while still asserting no
active routine, memory access or return. Current6d2aff17 retains all functional
oracles and reruns both native/next-command cloud stages. No unbounded acceptance.

Independent finite acceptance: [48907155515 witness review](phase4_i2c_next_read_command_finite_48907155515.json)
checks exact historical Git inputs, raw snapshots/config/log/status/VCD hashes,
wire START/A1/address ACK/first FF/controller ACK, seven real SRAM returns and
native controller endpoint. It then observes actual L1 O0 sequence1->0 with FF,
L0 I1 take of FF, and third actual TX command70FF **four clocks after the native
controller ACK take**. It uses functional producer sequence, not the later unused
load observer removed by cover optimization. Eleven decoder tests reject wrong
ACK/data/sequence/fabric take/command/order/latency/markers. This is finite-only;
failed diagnostic/induction are retained separately and no second wire byte is
accepted. It demonstrates that later integration is now connected and exercised.

## Current qualified-source unbounded acceptance — December 13

Run [49152676952](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49152676952)
on source revision `27d8e23bf806c952423b910c6470126c671274d0` now has an
independent acceptance receipt:
[phase4_i2c_next_read_command_acceptance_49152676952.json](phase4_i2c_next_read_command_acceptance_49152676952.json).
It verifies unbounded `smtbmc z3` induction, the actual ACK-to-next-command
cover decoded through native L1/L0/fabric/TX, the reset-reachable diagnostic,
the regenerated source graph, and both actual blocked/wrong L0 reply FAIL/VCD
controls. Solver times were257.838s safety,102.520s cover and89.166s diagnostic.

The accepted endpoint is native TX admission of command `70FF`, under the
explicit cold/static/read-only/initial-FF/no-reset and digital schedule
premises. The peer pauses before the next wire byte. This does not prove that
the second byte is transmitted, STOP, warm/repeated transactions, writes,
recovery or full L5b; those remain separate obligations.
