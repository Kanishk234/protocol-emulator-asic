# Inputs that do not keep to the chip's clock

A real device has its own clock. If one of its lines changes just when the chip looks, the chip may see the change one clock
later. Two lines that change together can then arrive one after the other. In our usual simulations every change comes at the
same distance from the clock edge, so they never show this. On December 26 we tested it on the Verilog of v1.1.0.

## The host link: proven

`scripts/formal_host_link.py` contains a host whose lines change at any moment. Each change is seen at once or one clock late, on
each line for itself. With SCK at no more than an eighth of our clock, and MOSI steady for one clock before and two after each
rise of SCK, the chip sees every bit once, in order and with the right value, in transfers of any length. MISO changes at most
3 clocks (60 ns) after SCK falls. At clk/8 this leaves 20 ns for the delays of the pads, the wires and the host.

## The protocol tests: simulated

`scripts/input_jitter.sh` runs the chip tests with a different input stage: each change on each of the 16 inputs, the host's
lines included, arrives after 2 clocks or after 3, at random. The I²C test device holds SDA for 3 clocks here, and the SWD test
starts at 7 clocks per bit, for the reasons below.

256 test cases ran:

- 233 pass as they are.
- 17 expect an exact number of clocks and got one more or less, with all data right. Seven measure the reaction (for
  example 8 clocks instead of 7), seven the length of chip select, and three how soon the chip lets go of a line.
- 6 show a real limit: one for the SPI target, one for I²C and four for eSPI, explained below.

## What it means for real devices

- **Reaction:** 7 clocks (140 ns) count from the clock in which the chip can see the change. A change right at a clock edge can
  be seen one clock later, and the answer comes after 8.
- **SPI target:** the controller has to pull chip select low 4 clocks (80 ns) before the first edge of SCK. In step with our
  clock, 3 were enough.
- **SWD:** 7 clocks per bit (7.1 MHz) and slower pass, with three different seeds each. 6 clocks (8.3 MHz) pass only if the
  inputs keep to our clock. With uncertain ones that test failed with all three seeds.
- **eSPI:** at 20 MHz a bit has only 2 clocks of the chip, and all four cases fail. We knew this limit from the design of the
  program. At 10 MHz (4 clocks) it passes with five answer times and three seeds each.
- **I²C:** SDA has to change later than SCL falls, as the chip sees them. Our test device changed SDA at once, and then
  the chip sometimes saw a START or STOP that was not there. With one clock (20 ns) more it works: 1, 2, 3 and 15 clocks pass,
  with two seeds each. Real devices wait longer: the I²C specification asks a sender to bridge the fall of SCL, with up to
  300 ns. A recording with only one sample every 25 clocks has the same problem, because
  both lines often change in the same sample.

## The chip of v1.2

On December 28 the same tests ran on the branch `v1.2-asic-clear` (source of `ef8daf31`), with new random numbers: 268 test cases, 0 fail.
244 pass as they are, 18 count one clock more or less with all data right, and 6 show the same limits as above: one for the SPI target, one
for the I²C recording and four for eSPI.

On December 29 they ran again on the source of step 5 (`63d29c70`), with other random numbers: 276 test cases, 0 fail. 252 pass as they
are, 18 count one clock more or less, and the same 6 show the limits.

## Limits

- The simulation shows the effect of a late change, not of the analog state behind it.
- Some tests were left out. Ethernet has a test with edges at real times, and it passes with 5 ns of jitter. Half a bit is only
  50 ns there, so another 20 ns are too much. Other tests compare two runs clock by clock, which makes no sense here.
