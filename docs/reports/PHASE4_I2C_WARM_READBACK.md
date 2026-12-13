# Native warm repeated-START stored-data readback

This integration now runs the actual program through a persisted-memory
sequence, rather than stopping after an initial FF read:

1. Cold A0/pointer/data write, native eight-byte page wrap, STOP and drained idle.
2. Without reset/configuration changes, START/A0 and restore the written pointer.
3. Repeated START/A1, transmit the actual stored data byte, receive controller
   NACK, then STOP with both lanes/guard drained and bus released.

Compiled L0/L1, native producers/consumers/fabric, guard, two-flop pad path and
owner mux remain connected. The literal one-clock SRAM model keeps the same
mutable word across transactions. No cached reply, lane take, or wire value
is supplied. Final read pointer uses256-byte wrap, distinct from eight-byte
write-page wrap. The next prefetch is untouched FF; routine entries stay outside
the EEPROM32..287 region.

## Checked endpoints

The warm stage checks11 native SRAM reads/returns after the original16 cold
accesses, seven actual RX publications, four actual TX command takes (three
ACKs then DATA70xx), eight raw read-data samples and final native pointer/cache/
flags/RPC/idle/producer release. It checks SDA setup before raw SCL rises and
rejects high-phase SDA changes except the intended START/repeated-START/STOP
phases, with no target low drive at those transitions.

The cold observer counters stop at their checked endpoint; new counters observe
the warm transaction. The old terminal-idle statement ends at the next START.
All native code, ROM images, existing cold assertions and endpoints remain;
a preservation test permits only those six epoch/wire bridges plus the new
monitor. No old single-transaction accepted graph is modified.

## Native debug results and pending symbolic proof

All27 native Icarus replays pass: nine pointer/data pairs at each profile.
The pairs are07/A5,00/00,00/FF,08/00,1F/FF,7F/5A,F8/01,FE/80,FF/FF.

| Warm schedule | High/low internal clocks | Checked SDA setup | Debug horizon |
|---|---:|---:|---:|
| Internal accelerated schedule |8/8; final data high at least13|5 clocks|1505|
| Exact1MHz |25/25|3 clocks|2805|
| Exact400kHz |60/65|5 clocks|5605|

The calibrated debug bench uses an explicit20ns clock and checks34 consecutive
SCL periods per named-rate case (1000ns or2500ns). Earlier uncalibrated debug
bench/logs are retained separately and are not the named-rate evidence.
Only the warm stage uses the named rate; its cold initializer retains the
existing accelerated schedule. These finite digital RTL checks have no SDF,
board or silicon claim. They do not establish all-pointer/data correctness or
unbounded full-profile composition. Raw logs are ignored in
build/warm-readback-profile-smoke/.

A deliberate native SRAM-return corruption changes the actual command to70A4
and decoded wire byte toA4 instead ofA5, and the new assertions fail. The first
probe compile omitted copied include files; it was not accepted. After supplying
the unchanged native includes, the actual corrupted return is observed. This
is a debug control, not a formal FAIL/VCD acceptance.

The two new cloud tasks quantify all65536 pointer/data pairs at the internal
schedule:1500-clock BMC, explicit completion by1490, and actual wrong-readback
FAIL/VCD. Both solver budgets are7200 seconds, with140-minute job limits.
Results and independent artifact acceptance remain required. Named-rate
profiles are prepared and debugged but not launched as symbolic proofs here.

No warm/general or unbounded theorem, arbitrary queued/multiwrite/recovery
composition, compiler flag or L5b exit is accepted by these debug results.
Phase4 stays3/9. Hardware/physical configuration is unchanged.

## Shorter START stress probes

[Eight source-bound native probes](phase4_i2c_short_start_probe.json) retain
the same warm graph and all setup/high-phase/memory/readback/idle assertions,
changing only START/repeated-START stimulus holds from40 clocks to13 clocks
at1MHz and30 clocks at400kHz. Pointer/data pairs00/00,07/A5,82/04,FF/FF all
pass. The20ns bench checks34 consecutive SCL periods in each case. No formal
result or accepted premise is changed; these finite cases help investigate
remaining START/guard composition without launching another long campaign.

## Independent cloud-result acceptance

The prepared reviewer, `scripts/ci/phase4_warm_readback_accept.py`, requires
the complete qualified source inventory and exact regenerated native/compiled
graph, profile, bound, compiler report and task snapshots. It recovers actual
completed solver logs/status and checks the last bounded step for a positive
result. A negative control must contain a warm native SRAM read of the actual
previously stored address and its corrupted return on the next clock; an
unrelated FAIL, cold read, correct return or missing prior store is rejected.
Seven decoder/inventory regressions pass. This prepares review of the running
cloud tasks; it does not accept a symbolic result before artifacts arrive.
