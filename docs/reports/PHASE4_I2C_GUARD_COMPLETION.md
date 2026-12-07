# Native I2C guard completion

The native lean TX with the compiled target's static period-two CLKGEN
configuration accepts one CTRL `0x3009` command after arbitrary idle, emits
exactly nine one-clock low pulses, and returns high/idle by observer age 20.
The observer starts at one on the clock after command acceptance. This closes
a component timing fact, not command delivery or the whole I2C program proof.

The scratch source adds only a read-only state port; stripping the export
restores the original functional text byte for byte. Assertions establish the
count/phase rank at every age, no pending command/WAIT/stretch state, and zero
fractional debt. Configuration comes from the actual compiled firmware image.

The [source-bound receipt](phase4_i2c_guard_completion.json) records unbounded
ABC PDR safety PASS in 1.723 seconds and both covers PASS in 2.518 seconds.
Changing the command count and preventing deselection each produces an actual
FAIL/VCD control (0.904/0.944 seconds). Sources and the compiled image are bound
in the receipt. No production RTL, pad ownership or physical input changes.

Run `python scripts/formal_i2c_guard_completion.py` in the project venv with the
pinned CAD Suite appended to PATH. Raw output is ignored under
`build/formal_i2c_guard_completion/`. Our separate formal workflow includes this
lemma. Native lane/fabric command delivery, U0 ACK interaction, subsequent
read/memory transactions and recovery remain distinct obligations. Phase 4
remains 3/9.
