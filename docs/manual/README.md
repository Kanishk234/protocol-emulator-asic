# TRIPWIRE manual

Three documents that explain the chip from the ground up, for version 1.1.

| Document | What it covers |
| --- | --- |
| [Appendix A: The TRIPWIRE ISA](appA.pdf) | What a program can use: registers, reflex slots, one page per instruction, pin units, the host's registers |
| [Appendix B: Assembly Language](appB.pdf) | How to write a program, and how it becomes the numbers the chip runs |
| [Appendix C: The Microarchitecture](appC.pdf) | What is inside: the data path, control logic, SRAM sharing, and clock-by-clock recordings |

**New to the chip?** Read B first. It assumes no background and builds a program step by step. Then read the first
four sections of C for how the hardware does it. Use A to look things up. Each one opens with the same short
introduction, so any of them can be read on its own.

The layout follows the style of the LC-3b appendices used in computer architecture courses. The text and drawings are our own.

## Rebuilding

The encodings, tables and example results are computed by `gen.py` from `spec/tripwire.yaml`, the compiler and
the model. With the project's Python environment active and [Tectonic](https://tectonic-typesetting.github.io)
installed, run this in `docs/manual`:

```
python gen.py
tectonic appA.tex && tectonic appB.tex && tectonic appC.tex
```

`examples/trace.json` holds the recordings behind the clock-by-clock tables. `examples/trace_chip.py` says how
to make them again.
