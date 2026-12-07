# Repeated SPI target transfers

This extends the earlier one- and two-byte lemmas for the default
`programs/spi_target.trw` image. It is a conditional digital proof, not SPI
conformance, a maximum-rate certificate or completion of the combined L5b gate.

## Checked path

The harness loads the actual compiled L0 slots, registers, constants and U0/U1
configuration. Native U0 receives arbitrary MOSI values and creates the DATA/CS
events that compete with HOST_IN service. Native channel producers and consumer
ports connect the lane to native U1. The path includes two-flop pad sampling,
pin selection, C_OE and the native four-unit pad-owner mux, with uio0 owned by U1.
Other units are inactive at that mux. The complete chip and physical host SPI
loader are not instantiated; configuration and ownership writes occur at boot.

The hardware files are copied unchanged into ignored proof output. The current
top's U0-full/U1-lean and merged-level/cache parameter settings are used. The
fixed channel endpoints match the four compiled blocking connections; this is
not an arbitrary multicast topology proof. HOST_OUT is always drained.

At every external rising SCK sample, the harness checks the owning pad's OE and
the expected MSB-first payload bit. It also checks that the real receive path
does not overrun, HOST_IN is free at every publication, no memory operation or
late flag occurs, and MISO is released after deselection propagates.

## Environment and limits

- Default mode 0, eight-bit words and `MISO_EDGE=rise`.
- Arbitrarily many bytes with arbitrary payloads, MOSI values and pauses.
- At least eight internal clocks from HOST_IN publication to the byte's first
  external sample. Every SCK high and low phase lasts at least two clocks.
- Each byte ends with at least five tail clocks, followed by at least five gap
  clocks before the next HOST_IN publication. CS may remain active or be
  released/reselected between complete bytes. These gaps are part of the proof.
- No reset, reconfiguration, owner change or partial-byte abort during accepted
  transfers. No analog, pad-delay, metastability, continuous zero-gap throughput
  or arbitrary physical-host service claim.

The compiled report is included verbatim in the source-bound receipt. It reports
the default pin settings and three reflex slots; its channel analysis explicitly
does not certify an end-to-end service rate. The proof establishes the stated
conditional sample property independently. It does not reinterpret the compiler
report as a general latency guarantee.

## Evidence and negative controls

The [receipt](phase4_spi_transactions.json) records unbounded ABC PDR safety,
two complete-transfer reachability witnesses, log/witness hashes and exact input
hashes. The covers reach three completed bytes with both CS boundary choices
observed, and a two-byte A5 case. They do not require another completed byte
after the final boundary choice; unbounded safety checks every later sample
allowed by the environment. No bound on the number of accepted bytes is used
in safety.

Only the cover run uses a fixed admissible schedule: advance whenever the
declared waits permit, transmit A5, hold MOSI low, and alternate the CS boundary
choice. Safety retains symbolic payloads, MOSI, pauses and boundary choices.
The cover input substitutions are confined to a separate scratch directory.
An unrestricted cover search hit the 180-second per-task timeout and was not
accepted; no safety premise or timeout was relaxed to obtain a receipt.

Four separate BMC controls must return a real FAIL with a VCD counterexample:
invert the native shifted bit; bypass C_OE; remove the first-sample setup wait;
and admit arbitrary partial-byte aborts. An ERROR or timeout is not accepted.
The last control preserves an important excluded environment: a one-clock CS
pulse can enqueue selection/deselection events faster than this firmware drains
them, setting RX overrun. This is not an accepted abort/recovery proof and is not
evidence that the qualified RTL violates its bounded-buffer contract.

An exploratory unrestricted-abort PDR run found a failure but its witness
converter errored. It was not accepted. A separate Z3 BMC run produced the actual
16-step counterexample; the maintained control reproduces it without relying on
that converter. Raw exploratory output remains ignored.

## Reproduce

```sh
scripts/setup_venv.sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_spi_transactions.py
```

Use the OSS CAD Suite release pinned in `.github/workflows/formal.yaml`.
The command regenerates the compiled images, copies native sources, runs safety,
covers and all four controls, then writes
`build/formal_spi_transactions/result.json`. A failed rerun removes the old
receipt before starting. The separate `formal` workflow runs this command and
uploads the directory. No official template workflow was changed.

The remaining L5b work includes I2C lane/fabric/guard and memory/recovery
composition. This SPI result also leaves partial-byte abort service and faster
interbyte host schedules outside its acceptance scope. Phase 4 remains 3/9.

## Published CI verification

Formal run [47602504580](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47602504580)
passes at d1bfc16. The artifact's 57 source hashes, recorded logs and all six
cover/control VCD hashes were checked; [acceptance receipt](phase4_spi_ci_acceptance_d1bfc16.json).
The same symbolic-safety/fixed-cover separation and documented premises hold.
This accepts the repeated default-SPI result within its scope, not the full
Phase 4 L5b gate or unrestricted abort/recovery.
