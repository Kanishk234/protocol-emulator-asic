# Additional SPI and UART firmware on the frozen core

Two separate firmware images fill the SPI mode/word-size and UART parity gaps.
The existing examples, RTL, physical configuration and official workflows are
unchanged. These additions use general instructions, channel filters and timed
pin primitives already present in the qualified chip.

| Firmware | Model | Icarus RTL | Verilator RTL | Qualified official netlist |
|---|---:|---:|---:|---:|
| `spi_controller_modes.trw` | 18 passing checks, including the default and a broken-barrier control | 17/17 | 17/17 | 17/17 |
| `uart_even_parity.trw` | 4/4 | 9/9 | 9/9 | 9/9 |

There are no failures or skips in these accepted results. Native counts include
one final matrix-completeness check. The receipts bind all software inputs,
XML/logs and capture hashes: [SPI](phase4_spi_modes_qualification.json) and
[UART](phase4_uart_parity_qualification.json). The gate tests use the exact final
netlist from official main run 47246278170, with the qualified standard-cell,
UDP and SRAM simulation models. They are functional simulations without SDF;
they do not provide new physical timing or silicon measurements.

All 24 per-case matrix captures are byte-identical across both RTL simulators
and the qualified gate replay at the recorded 20 ns sampling resolution.
Verified copies are archived by content hash under ignored build output.
For parallel local runs, use a separate result directory per simulator so its
capture filenames stay isolated. CI jobs already have separate filesystems.

## SPI mode and word-size recipes

This program uses five reflex slots, two constants and four existing pin units.
The tested matrix covers modes 0–3, 8/16-bit MSB-first words and clock periods
20/50 clocks (2.5/1 MHz within each word). The first reply and subsequent echo
words check both directions. Independent sigrok decoding checks each capture.
CS rises after the final trailing edge.

| Mode | SCK_IDLE | TX_EDGE | RX_EDGE | PRELOAD |
|---|---:|---|---|---:|
| 0 | 0 | fall | rise | 1 |
| 1 | 0 | rise | fall | 0 |
| 2 | 1 | rise | fall | 1 |
| 3 | 1 | fall | rise | 0 |

The compiler exposes these general pin settings explicitly. For example:

```sh
source .venv/bin/activate
PYTHONPATH=tools python -m tripc programs/spi_controller_modes.trw \
  -p PERIOD=20 -p WORD_BITS=16 -p SCK_IDLE=1 \
  -p 'TX_EDGE="fall"' -p 'RX_EDGE="rise"' -p PRELOAD=0 \
  -o build/spi-mode3-16.json -r build/spi-mode3-16-report.md
```

The default recipe remains mode 0, 8 bits, period 10. Default-image checks are
tracked separately from the period-20/50 matrix. These results establish tested
settings, not the maximum SPI speed or sustained host throughput.

The draft exposed two firmware issues. A SYNC completion barrier now keeps the
next word or CS change behind the clock burst; removing it in a scratch image
fails the model's CS-ordering assertion. RX is also qualified by CS so mode 3
cannot count the native startup transition to idle-high as a data clock. The
reference edge oracle and expected words were retained during both fixes.

## UART even parity

This program uses both existing lanes: four TX slots and five RX slots. TX uses
PAR's flag to choose the even-parity frame bit, then SHOR builds the frame. RX
checks start/stop bits, then total parity, before forwarding DATA or raw ERR.
No routine or additional hardware is needed.

TX and RX are tested separately at 9600, 115200, 460800 and 1 Mbaud. Each case
has eight frames. RX injects two parity faults and one stop fault and checks the
following valid frames, raw error words and native status. Independent sigrok
8E1 decoding validates the captured bytes. The model additionally exercises TX
and RX together with its model host.

The 1 Mbaud cases are finite bursts. They do not establish sustainable host
throughput or simultaneous TX/RX at that rate. The accepted default 8N1 UART
L5b theorem does not automatically extend to this new image; this matrix is
simulation evidence with its stated limits.

## What remains

The [default-image and legacy 8N1 endpoint receipt](phase4_default_and_uart_rate_qualification.json)
records another 7/7 checks on each RTL simulator and the qualified netlist.
It covers the actual SPI mode-0/8-bit/period-10 image, both UART 8E1 default
directions, and four-frame legacy RX bursts at 9600 and 1 Mbaud with bad-stop
reporting and recovery. The separate [I2C write-side arbitration matrix](PHASE4_I2C_ARBITRATION.md)
now passes model, both RTL simulators and the qualified netlist: 35 native/gate
checks include loss/recovery at PERIOD=500/124 and sampled Standard/Fast timing
at PERIOD=500/130. Those results do not supply a 1 MHz arbitration case or
reads/repeated START in that separate image. The wider
[protocol-matrix audit](PHASE4_PROTOCOL_MATRIX_AUDIT.md) retains those rate/error
coverage questions. This report removes no requirement or coverage bin.
SPI/I2C target L5b composition, toggle-gap review and the final freeze
qualification remain open.
