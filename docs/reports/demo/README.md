# TRIPWIRE demo captures

| Figure | What the simulation shows |
| --- | --- |
| [I2C ACK at 1 MHz](i2c-ack.png) | 0x2A responds to its write address. The resolved SDA line is low when SCL rises on the ninth clock. |
| [UART multicast](uart-multicast.png) | One received frame feeds the echo path and the host capture path. The test checks both destinations and framing recovery. |
| [UART loopback](uart-loop.png) | The transmitted and received waveforms at 460800 baud agree with the model's byte check and the sigrok decoder. |

The figures use digital model VCDs and sigrok annotations. Capture and
image hashes, decoder settings and windows are in [waveforms.json](waveforms.json).

From the project venv with sigrok-cli and matplotlib installed, use a
fresh scratch directory. The commands write regenerated figures there
so you can review them alongside the published images. Pytest's parameter indices below refer to the
frozen source revision.

```sh
captures=$(mktemp -d)
python -m pytest -q \
  tools/kernels/tests/test_i2c_target_eeprom.py \
  tools/kernels/tests/test_uart_bridge.py \
  tools/kernels/tests/test_metamorphic_loop.py \
  --basetemp="$captures" \
  -k 'memory_transactions or multicast_and_framing_recovery or (two_lane_loop and uart)'
python tools/phase5_demo.py \
  "$captures/test_i2c_memory_transactions_42/i2c_memory.vcd" \
  "$captures/test_multicast_and_framing_rec0/uart_multicast.vcd" \
  "$captures/test_two_lane_loop_and_random_1/uart_460800_None.vcd" \
  "$captures/figures"
```

## Read the compiler report

```sh
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o /tmp/tripwire-uart.json -r /tmp/tripwire-uart.md
```

The default 115200-baud UART uses four of L0's twelve slots, two states,
two constants and no SRAM routine. The Pins table shows two 10-bit shifters
with a nominal period of 434.0278 clocks per bit at 50 MHz. The Reaction
table reports conditional local selection for urgent slots. The UART has
zero urgent slots, so its table is empty. The Channel graph flags accepted
tags that the current lane cannot dequeue. Consult the [linked I2C
budget](../PHASE3_ACK_EDGE_BUDGET.md) for an example with explicit edge and
readiness assumptions and the [L5b receipt](../phase4_l5b_combined_ci_1412f52b.json)
for the separate compiled-program checks.
