# PYNQ-Z2 build

Test results: [RESULTS.md](RESULTS.md). Test list: [TEST_PLAN.md](TEST_PLAN.md).

One bitstream holds the full TRIPWIRE design. The board's ARM processor
loads firmware into it over the chip's real host SPI port, so changing
protocol means loading new firmware, not a new bitstream.

```sh
source .venv/bin/activate
scripts/check_pynq_adapter.sh
scripts/check_pynq_partners.sh
python scripts/build_pynq_z2.py
```

The first two scripts simulate the board adapter and the whole system
with real firmware. The last needs Vivado with Zynq-7000 support and writes the `.bit`, `.hwh`, reports and hashes
to `build/pynq-z2-vivado-*/`.

## Processor side

| Block | Address | Use |
| --- | --- | --- |
| AXI Quad SPI | `0x41E00000` | Host SPI. Use mode 0, MSB first, manual chip select. SCK is 3.125 MHz |
| AXI GPIO channel 1 | `0x41200000` | Control byte, see `tripwire_pynq_core.v`. Bit 0 releases the core reset. Starts at 0 |
| AXI GPIO channel 2 | `0x41200008` | Bit 0: IRQ. Bit 1: core running |
| `host_stream` | `0x43C00000` | Moves HOST_IN and HOST_OUT tokens over the host SPI port, with room for 1024 and 4096 |
| AXI UART Lite | `0x42C00000` | Test partner, 115200 baud |
| AXI Quad SPI | `0x41E10000` | Test partner, SPI controller at 186 kHz |
| AXI IIC | `0x41600000` | Test partner, I²C controller at 100 or 400 kHz |
| `replay` | `0x43C10000` | Test player: plays a recorded simulation and compares all outputs on every clock |
| AXI DMA | `0x40400000` | Feeds the test player from memory |

`peer_devices.v` adds an I²C memory at address `0x50` and an SPI device
for the chip to control.

The 50 MHz core clock is FCLK0 from the processor. The partners use
FCLK1 at 47.6 MHz so they are not in step with the core. Reset the core before
each firmware load. BTN0 also resets it.

## Pmod B: protocol pins

| Pin | FPGA | Signal | Pin | FPGA | Signal |
| --- | --- | --- | --- | --- | --- |
| 1 | W14 | `ui0` | 7 | V16 | `uio0` |
| 2 | Y14 | `uo1` | 8 | W16 | `ui2` |
| 3 | T11 | `ui1` | 9 | V12 | `uio1` |
| 4 | T10 | `uo0` | 10 | W13 | `uo2` |

Pins 5 and 11 are ground, 6 and 12 are 3.3 V. Use 3.3 V signals only.
I²C needs external pull-ups to 3.3 V on `uio0` and `uio1`.

The `uo` pins are released during reset. After reset, any `uo` pin that
the loaded firmware does not use drives low, so disconnect an SPI flash
from `uo2` before loading firmware that does not own its chip select.

## Pmod A: logic analyzer outputs

| Pin | Signal | Pin | Signal |
| --- | --- | --- | --- |
| 1 | Host CS_n | 7 | IRQ |
| 2 | Host SCK | 8 | Core reset_n |
| 3 | Host MOSI | 9 | `uio1` |
| 4 | Host MISO | 10 | `uio0` |

Leave the Raspberry Pi header empty because it shares these pins.

## Run it from Jupyter

```sh
python scripts/package_pynq_z2.py build/pynq-z2-vivado-XXXX --replays fpga/pynq-z2/recordings
```

Upload the resulting `tripwire_pynq.zip` to Jupyter, unzip it on the board
and open `tripwire/tripwire_bringup.ipynb`. It checks the chip ID, then
switches between UART, SPI and I²C firmware on one bitstream with no
wiring. These are self-checks, not tests against separate devices:

| Check | What it covers |
| --- | --- |
| UART | Frames leave through pin `uio0` and are read back from it |
| SPI | The controller samples its own MOSI inside the chip |
| I²C | The controller drives an empty bus and must see a NACK and `ff` |

It then runs the chip against the separate partners, connected inside
the FPGA. In the last of these tests, `partners.three_at_once`, a UART, an SPI
controller and an I²C controller talk to the chip at the same time. It needs a build
from December 25, 2026 or later, and it runs only inside the FPGA, because two of its pins
have no header.

`tripwire_demo.ipynb` switches protocols live, runs UART and I²C at the same
time, plots the signals and plays every recording.

### All checks in one go

```sh
cd tripwire && python3 tools/host/full_check.py      # as root, in a terminal of Jupyter
```

It runs the checks above, 50 long UART bursts, every recording, `switching.py` and an hour of random tests, all without
wires, and writes `full_check.log`. It goes on after a failure and ends with one line for each step.

`tools/host/switching.py` needs a chip from v1.2 on. It loads programs over each other without a reset
([ARCHITECTURE.md](../../docs/design/ARCHITECTURE.md), H2a), while the old one is in the middle of something. After each switch a protocol test
must pass.

Random programs can be recordings too. `scripts/random_replays.sh OUT SEED...` runs them in simulation, where the model
agrees with the chip after every clock, and writes one recording for each 25 programs. Add `OUT` behind `--replays` when you
pack the zip. The FPGA then has to do the same on all 24 output signals in every clock.

## A real device: the board's audio chip

The board has an ADAU1761 audio chip whose I²C wires reach the FPGA. `tripwire_audio.ipynb` lets TRIPWIRE set it up
and read it back with the shipped `i2c_controller` program. It needs no wires.

| Signal | FPGA | Direction |
| --- | --- | --- |
| SDA, from `uio0` | T9 | Both ways. The FPGA only pulls it low |
| SCL, from `uio1` | U9 | Both ways. The FPGA only pulls it low |
| Clock for the audio chip, 12.5 MHz | U5 | Out |
| Address pins, both high, which gives address `0x3B` | M17, M18 | Out |
| I²S bit clock, data and left/right clock, from `uo0`, `uo1` and `uo2` | R18, G18, T17 | Out, only while sound plays |
| I²S data from the audio chip, to `ui0` | F17 | In |

The pins are those of the [PYNQ base design](https://github.com/Xilinx/PYNQ/blob/v2.7.0/boards/Pynq-Z2/base/vivado/constraints/base.xdc).
The audio chip could drive the two I²S clocks itself. So the FPGA leaves them alone until the audio chip has confirmed
over I²C that it only listens. The first test switches no audio output on. With a logic analyzer, the I²C wires can be seen on
Pmod A, pins 9 and 10.

The last part of the notebook plays sound with the shipped `i2s` program, first a test tune and then any WAV file. It needs wired
headphones in the HP+MIC jack.
One person has listened to it so far. [What they heard](RESULTS.md#sound-in-headphones).

**The same chip over SPI.** The audio chip also has an SPI port. This needs a build from December 27, 2026 or later. The first
command writes and reads settings and random bytes, without sound. The second serves a page at `http://BOARD:8000` that plays a
WAV file. Its buttons move the music between the ears and change the volume while it plays, and every setting is read back. Both have
[worked on the board](RESULTS.md#the-audio-chip-over-spi-while-it-plays):

```bash
sudo -E python3 -m host.audio_spi ../tripwire_pynq_z2.bit --test
sudo -E python3 -m host.audio_spi ../tripwire_pynq_z2.bit song.wav
```

SPI and I²S together would need six pin units, and TRIPWIRE has four. So the audio chip makes the sound clocks here, and
[spi_i2s.trw](../../programs/spi_i2s.trw) follows them. **To use I²C again, switch the board off and on.** The audio chip stays
with SPI until it loses power.

## A Linux terminal through TRIPWIRE

```bash
sudo -E python3 -m host.console ../tripwire_pynq_z2.bit
```

The page at `http://BOARD:8000` is a terminal. You log in to the board's own Linux and type commands. Every letter crosses
TRIPWIRE's UART (`uart.trw`, 115200 baud) on its way there, and so does every letter that comes back. Hold TRIPWIRE in reset
with the button and the terminal stops. Another button sends 10,000 random bytes each way and compares them.

The other end of the UART is a Xilinx block in the same FPGA, so the wire never leaves the board. A small script connects that
block to the Linux login. It has [worked on the board](RESULTS.md#a-linux-terminal-over-uart). The page sends your password without encryption: use it only on a direct cable to the board.

## A volume control: UART, I²C and SPI at once

This needs a build from December 27, 2026 or later. Connect a phone or laptop to the LINE IN jack with a 3.5 mm cable, and headphones
to HP+MIC. Start with a low volume on the phone.

```bash
sudo -E python3 -m host.volume ../tripwire_pynq_z2.bit --test      # 20,000 random keys, no music needed
sudo -E python3 -m host.volume ../tripwire_pynq_z2.bit
```

Press + or − on the page at `http://BOARD:8000`. TRIPWIRE runs [volume_control.trw](../../programs/volume_control.trw) and does the
rest without help from the processor:

1. The key arrives over UART.
2. TRIPWIRE works out the new volume and writes it to the audio chip over I²C.
3. It reads the volume back. Only if that is right does it go on.
4. It hands the value to the volume bar over SPI.

In simulation a key takes about 0.5 ms to reach the bar. Keys that arrive meanwhile are not lost, so in a burst all three protocols
are on their wires at the same time. Any other letter goes the same way but leaves the volume as it is.

The music goes straight through the audio chip, not through TRIPWIRE. The audio chip is a real device from another company. The
other ends of UART and SPI are Xilinx blocks in the same FPGA, and UART is used in one direction only.

## A volume control that is also a monitor

This needs a build from December 28, 2026 or later. It also uses UART, SPI and I²C at once, but two of them with real devices.

1. Connect a phone to LINE IN with a 3.5 mm cable, and headphones to HP+MIC. Start with a low volume on the phone.
2. Connect a laptop to the HDMI **input** with an HDMI cable. Never use the HDMI output for a laptop.
3. Run these in the folder `tools` on the board. The first needs neither music nor a laptop:

```bash
sudo -E python3 -m host.volume_monitor ../tripwire_pynq_z2.bit --test
sudo -E python3 -m host.volume_monitor ../tripwire_pynq_z2.bit
```

Press + or − on the page at `http://BOARD:8000`. TRIPWIRE runs [volume_monitor.trw](../../programs/volume_monitor.trw):

1. The key arrives over UART.
2. TRIPWIRE works out the new volume and writes it to the audio chip over SPI.
3. It also writes it into the name of a monitor, such as `VOLUME 13`. The laptop reads that name over I²C and shows it in its
   display settings.

A laptop reads the name only when a monitor is plugged in. So one second after the last key, the board's processor unplugs the monitor
and plugs it in again. This is one wire of the HDMI input, and nobody has to touch the cable. The screen of the laptop may flicker.
While the laptop reads, the processor sends letters that leave the volume as it is, so that UART and SPI are busy too.

TRIPWIRE does not read the volume back from the audio chip here. The music goes straight through the audio chip, and the other end of
UART is a Xilinx block in the same FPGA. **To use I²C with the audio chip again, switch the board off and on.**

## Partners through real pins

Power the board off and wire one partner at a time. Both ends are on
this board, so no ground wire is needed.

| Partner | Pmod B pin to Arduino pin |
| --- | --- |
| UART | 4 to AR0, 1 to AR1 |
| SPI controller (chip is target) | 3 to AR2, 1 to AR3, 8 to AR4, 7 to AR5 |
| SPI device (chip is controller) | 4 to AR6, 2 to AR7, 10 to AR8, 1 to AR9 |
| I²C | 7 to AR10, 9 to AR11, plus a pull-up from each to 3.3 V |

The FPGA's own pull-ups are weak. Use 2.2 to 4.7 kΩ resistors for I²C.

## Plugs on the board

These need a build from December 25, 2026 or later. The monitor has [worked with a real laptop](RESULTS.md#a-laptop-finds-a-monitor).
The keyboard is simulated only so far.

**A PC sees a monitor.** An HDMI cable from the PC to the HDMI **input**, never to the output, which supplies power. Only the wires that identify a monitor are
connected, so there is no picture.

```python
board.connect("monitor")
board.load(tripc.compile_file("programs/edid_monitor.trw")[0])
board.plug_monitor()            # the PC now looks for a screen, and should find one called TRIPWIRE
```

**TRIPWIRE controls a TV.** An HDMI cable from the HDMI **output** to a TV, never to a PC. TRIPWIRE
talks on the CEC wire. Turn on HDMI-CEC in the settings of the TV (LG calls it SIMPLINK). This needs a build from December 26, 2026 or
later. It has [worked with a real LG TV](RESULTS.md#a-tv-obeys). In the folder `tools` on the board, for HDMI input 1 of the TV:

```bash
sudo -E python3 -m host.tv_remote ../tripwire_pynq_z2.bit --input 1
```

Then open `http://BOARD:8000` on a computer. The page has buttons for on, off and "who are you?", and shows the conversation as
a chat. TRIPWIRE makes and checks all the bits. The board's processor chooses the messages and serves the page.

**Text on the whole screen.** The page also has a text box and a Show button, for up to 5 rows of 20 characters. Until the
first text there is no picture, and the TV says that it has no signal. TRIPWIRE sends the letters with `uart.trw`. A separate
circuit in the FPGA, [text_screen.v](text_screen.v), draws the picture (1280 × 720, 60 Hz) and returns every letter, so the
page knows that they arrived. TRIPWIRE does not make the picture.

**A PC sees a USB keyboard.** Load the firmware before you plug in.

| USB wire | Goes to |
| --- | --- |
| D− (usually white) | AR12, and 1.5 kΩ from there to 3.3 V |
| D+ (usually green) | AR13 |
| Ground (usually black) | GND |
| 5 V (usually red) | **Nothing.** It can damage the board. Tape it off |

Cable colors vary, so check them with a meter. Use a USB hub between the PC and the board.

```python
from host.keyboard import type_text
board.connect("usb")
board.load(tripc.compile_file("programs/usb_ls_keyboard.trw")[0])
# plug in, wait until the PC has found the keyboard, and click into an empty text editor
for value in type_text("Hello from TRIPWIRE"):
    board.push(value)
```

## LEDs

LED0 blinks with the core clock, LED1 shows the core is out of reset,
LED2 shows IRQ and LED3 shows host SPI activity.
