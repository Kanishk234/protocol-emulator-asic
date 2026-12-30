# TRIPWIRE write-up

Start with the [overview](0-overview.pdf). It takes about ten minutes.

| Document | What it covers |
| --- | --- |
| [0. Overview](0-overview.pdf) | The idea, how it differs from PIO and PRU, what it can speak, the results and the limits |
| [1. Architecture](1-architecture.pdf) | How the chip is organized, and why |
| [2. ISA](2-isa.pdf) | Every instruction, pin setting and register, for looking things up |
| [3. Microarchitecture](3-microarchitecture.pdf) | What the circuits do on each clock, the layout and the area |
| [4. Toolchain](4-toolchain.pdf) | How to write a program and run it |
| [5. Verification](5-verification.pdf) | How we know that it works, what we do not know, and how we used AI |
| [6. Demos](6-demos.pdf) | What it has done on real hardware: TRIPWIRE plays music through an audio chip, controls a TV, pretends to be a monitor, carries a Linux terminal and speaks three protocols at once |

If you have half an hour, read 1 and 5. To learn to program the chip, read 4. The last page of 0 explains the words that
the others use.

They describe version 1.2 of the chip. The demos in the last one ran with version 1.1. TRIPWIRE was made by Kanishk Sama, Krithik Sama, Aditya Patra and Anish Vivek.

The layout follows the style of the LC-3b appendices used in computer architecture courses. The text and drawings are our own.

## Rebuilding

`source/gen.py` computes the encodings, tables and example results from `spec/tripwire.yaml`, the compiler and the
model. With the project's Python environment active and [Tectonic](https://tectonic-typesetting.github.io) installed:

```sh
cd writeup/source
python gen.py
for f in [0-6]-*.tex; do tectonic -o .. "$f"; done
```

`source/examples/trace.json` holds the recordings behind the clock-by-clock tables in document 3.
`source/examples/trace_chip.py` says how to make them again.
