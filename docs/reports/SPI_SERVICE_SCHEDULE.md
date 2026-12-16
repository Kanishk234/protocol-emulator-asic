# Screen planned external SPI target workloads

The check below concerns the default programmable SPI **target**, not the chip's
separate host SPI configuration link. Start from the [scoped proof](PHASE4_SPI_TRANSACTIONS.md):
default mode 0, 8-bit bytes, rising-edge sample, no reset/reconfiguration/pad
ownership change during the workload. One-clock select/deselect before the
first bit is outside that proof and can overrun the event producer.

Run `python scripts/check_spi_service_schedule.py planned.json`. Example:

```json
{
  "continuous_host_out_drain": true,
  "bytes": [
    {"publication": 0, "first_sample": 8,
     "phases": [2,2,2,2,2,2,2,2,2,2,2,2,2,2,2],
     "tail": 5, "gap": 5, "complete": true, "partial_abort": false}
  ]
}
```

All times are in internal clocks; each byte's phase list starts at its first
sample and alternates high/low through the eighth falling edge. Tail starts
at that final edge; gap ends no later than the next HOST_IN publication.
The schedule describes complete bytes, not general SPI abort tolerance. The
tool rejects inconsistent declared clocks; it does not measure the real
wires, enforce a timing contract on external hardware, or certify an in-system
HOST_OUT drain. Keep the proof's assumptions and the existing fast-CS negative
control. No RTL or physical constraints are changed.
Additional CS pulses are not represented by the JSON. Keep CS changes at
complete-byte boundaries and do not issue extra pulses, even between entries.
