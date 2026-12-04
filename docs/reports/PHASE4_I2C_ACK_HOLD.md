# Conditional I2C ACK/NACK transmitter proof

The native linked transmitter passes unbounded setup/hold proofs for both
declared profiles. It loads the U0 configuration compiled from the shipped
guarded I2C memory program, with a native two-flop SCL synchronizer and the
qualified FULL=1/USE_LEVEL_CACHE=1 parameters.

| Profile at 20 ns | Minimum response high / next low | Required setup | Result |
|---|---|---|---|
| Fast-mode, 400 kHz use | 30 / 65 clocks | 5 clocks (100 ns) | Unbounded safety PASS; ACK and NACK covers reached |
| Fast-mode Plus, 1 MHz use | 13 / 25 clocks | 3 clocks (60 ns) | Unbounded safety PASS; ACK and NACK covers reached |

These are the existing edge-budget requirements, not relaxed limits. The runner
refuses changed profiles until reviewed. Either level is symbolic: ACK must
drive low, while NACK must release. The checker requires a continuous correct
interval before the external sampling rise, the correct level throughout
SCL-high, and release after the following fall. Arbitrarily extended high/low
intervals are allowed; covers demonstrate completed ACK and NACK cases.

Two deliberate scratch-RTL faults are rejected with concrete SMT traces:
suppressed ACK drive fails setup at step 40, and release on the synchronized
ACK rise fails high-phase hold at step 44. Neither native source nor firmware
is changed. The [local receipt](phase4_i2c_ack_hold.json) binds all inputs and
records proofs, covers and fault controls.

## Premises and remaining work

This is a transmitter lemma. An idle, enabled and continuously selected unit
receives one ready one-bit DATA command no later than eight clocks into the
preceding high interval. The command delay is symbolic from zero through eight;
completed ACK/NACK covers use the latest allowed delivery. The cover checker
reads the VCD and requires exactly the declared external high/low intervals. No competing commands, restart, stretching, preload or carrier are
allowed. The command's delivery deadline is not proved by this harness. It
checks open-drain drive intent, not external resistor/capacitance, pad delay or
analog rise time. The cached/merged output wrapper and full host/fabric are not
part of this transmitter-only proof.

Full I2C L5b must still establish command delivery from the actual compiled lane
and RX path, guard selection and relevant memory-service premises. Those need
composition with this setup/hold property across addressed transactions and
recovery. Existing finite ACK traces are separate evidence. The Phase 4 L5b
exit item remains unchecked.

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_i2c_ack_hold.py
```
