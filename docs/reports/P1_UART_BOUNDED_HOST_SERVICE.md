# P1 rolling UART: bounded host service with the existing SDK

Use **48-word batches** with the rolling UART profile when startup headroom
matters. Do not wait until the 128-word ring is nearly full to start servicing
it. This is an opt-in application policy, not a new Reader feature or a change
to the default firmware, hardware, or host API.

```python
from host import Host
from host.rolling_core import open_uart_ring

reader = open_uart_ring(Host(spi_exchange), arm_id=current_arm_id, burst=48)
batch = reader.read(min_words=48)
```

Bind to the running firmware's unique arm ID with one exclusive host owner.
Read again on a bounded schedule if no full batch is available. For a known
tail or when sparse data hits an application age limit, request the smaller
minimum explicitly; the high-rate results below use full batches before the
known tail. Hand off the data before calling `release_accepted(batch)`; keep
polling that same batch until the hardware cursor confirms it before reading
the next one. On `StreamFault`, stop and explicitly resynchronize. Do not
clear the fault and assume the stream was complete.

## What changed in the benchmark

The reference was published commit
`51b77d33440d161c9a25f9fdc782849ce15c3aae`. Host SPI transfers used the
unmodified SDK, firmware UART ring, and chip RTL. A test-only additional
passive external SPI receiver occupied a separate pin unit, lane and SRAM
region. Each comparison started with 64 committed, unreleased words; source
UART continued at one 8N1 frame per 240 clocks (4.8 µs at a modeled 50 MHz,
approximately 2.083 Mbaud). One passive SPI capture recorded 64 exact bytes
concurrently. The controlled pause is **additional** to the initial fill.

| First → subsequent batch | Pause | UART rejected frames | Returned / 208 | Peak ring | Service to first release |
|---|---:|---:|---:|---:|---:|
| 64 → 64 | 13 frames | 0 | 208 | 128/128 | 12,401 clocks |
| 64 → 64 | 14 frames | 15 | 64 | 128/128 | 12,401 clocks |
| 16 → 64 | 14 frames | 63 | 16 | 128/128 | 6,277 clocks |
| 32 → 64 | 14 frames | 47 | 96 | 128/128 | 8,305 clocks |
| 48 → 64 | 14 frames | 0 | 208 | 128/128 | 10,357 clocks |
| 48 → 64 | 16 frames | 2 | 112 | 128/128 | 10,357 clocks |
| 56 → 56 | 14 frames | 0 | 208 | 125/128 | 11,377 clocks |
| **48 → 48** | **14 frames** | **0** | **208** | **121/128** | **10,357 clocks** |
| 48 → 48 | 16 frames | 0 | 208 | 123/128 | 10,357 clocks |
| 48 → 48 | 20 frames | 0 | 208 | 127/128 | 10,357 clocks |
| 48 → 48 | 22 frames | 0 | 208 | 128/128 | 10,353 clocks |
| 48 → 48 | 23 frames | 31 | 48 | 128/128 | 10,353 clocks |
| 48 → 48 | 70 frames | 79 | 0 | 128/128 | None; loss before service |

The 64-word/14-frame control fails at the 130th offered frame. A red fault
means the SDK stopped: not every word it didn't return was rejected at the
wire. At 70 frames the ring overflows **before** the first host transfer,
so no read policy can recover that input.

Fixed 48 advances the first release by **2,044 clocks (40.88 µs)** over
fixed 64 at the matched 14-frame pause and leaves **seven** ring words unused
at peak. Smaller first-only reads released sooner but did not free enough room
to finish the following 64-word batch. The fixed setting needs more host
transactions: 56 in the 208-frame fixed-48/14-frame arm, versus 45 for
fixed-56/14-frame. A separate **1,024-frame continuous** Verilator run
returned every byte for fixed-48/14-frame at the same 121/128 peak across
repeated wraps; it used 247 transactions vs. 226 for the passing fixed-64
reference at a shorter 13-frame pause. Between full 48-word batches the
confirmed-release cadence was 11,387–11,660 clocks. It can exceed the
11,520-clock arrival time for 48 more frames at some wrap positions. The measured
startup/occupancy advantage is not an assertion of greater steady throughput.

The 22-frame pass had no ring headroom; do **not** use it as a service deadline.
Schedule earlier, allow margin for real host delay and jitter, and keep the
sticky overrun as a real failure. This is finite directed digital evidence,
not a bandwidth guarantee for unbounded stalls, arbitrary mixes, other host
SPI rates, command port contention, or the physical chip.

## Repeat the regression

With the project venv active and Cocotb 2.0.1, run:

```bash
set -e
for sim in icarus verilator; do
  make -C test_internal/chip SIM="$sim" WAVES=0 \
    SIM_BUILD="sim_build/p1_service_$sim" COCOTB_RESULTS_FILE="results_p1_service_$sim.xml" \
    COCOTB_RANDOM_SEED=4194304 COCOTB_TEST_MODULES=test_uart_ring_service
done
```

The [opt-in test](../../test_internal/chip/test_uart_ring_service.py) checks
matched source pads and precondition, exact per-frame acceptance, SRAM order,
commit/release accounting, and overrun detection including deliberate loss.
It also repeats the 1,024-frame workload. It does not change the legacy
qualification or automatic branch workflow.
