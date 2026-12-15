# Directed I²C read: first controller response through native L1

Opt-in Icarus simulation only. This does not register a workflow or replace a
formal, CI, physical, or competition gate. Run from a trusted checkout with
LF files, the project Python 3.11+ venv and trusted Icarus **12.0** on PATH:

    python -IB test_internal/verification_kit/i2c_l1/run.py

Or run the same script outside a checkout with `--repo /path/to/checkout`.
For unpacked Icarus, put its bin directory on PATH and pass `--ivl-dir` with
its backend directory. Use a trusted temp location. No checkout writes,
automatic installs, live network, historical build folders or SBY runs.
The three compile jobs have 15 s each, each simulation and tool check 5 s.
Interrupts, unsupported formats/tools or changed inputs are not passes.
The byte-exact replay is intentionally narrow: tested on Linux, Python
3.11.18 and Icarus 12.0 stable. No cross-platform or other build claim.

## What is checked

* Logical source reference: `8d2a95c3ae624690077c06562ee2ba42d78a7b0b`.
  Input identity is by content, **not** the current Git HEAD. Pin the
  committed static-owner manifest before reading its 79 source hashes,
  plus the guard-service and ACK trace helper imports. Stage only those
  inputs before importing native generators. Historical PASS values in
  that manifest never grade this test.
* Recompile the EEPROM guard image and regenerate both owner and native
  first-ACK templates. Check output digests, splice in the native L1 and
  one-clock read-only compiled ROM, disambiguate eight procedural else
  branches in Icarus, add response stimulus/observations, and check the
  exact generated harness and bench. No forced memory take, surrogate L1
  or injected queue traffic. Two inherited boot host_sel truncation
  warnings (four bits to three, actual indices 0–3) may appear.
* 216 pre-edge observations per run. Static pad owners (16 U0, 15 U1),
  digital feedback, one cold A1 → ACK → FF. Fixed START hold 40, normal
  low/high 4, final address high 13. First controller response high 4/5
  clocks, ACK or NACK. The endpoint of the first FF read is sample 203.
  Relative clocks: RX +6; L0 take +7; response load +8; L1.I1 take +9;
  L0.O1 release +10. ACK reloads cached FF +10, L0 takes +11, L1.O0
  releases +12. NACK returns to idle without reloading. No assumption of
  a next byte already waiting before the controller response.
* The SystemVerilog response monitor stops at the head. Its inherited
  formal-only cover/deadline statements are **not** evidence here.
  The Python cycle oracle sees both lane and fabric handshakes and checks
  the subsequent release. The oracle is not told which fault to expect.
* Successful exit emits JSON: **4 clean passes, 8 expected rejections**.
  Four wrong-bit cases invert O1 bit zero from the FF endpoint (including
  an unavailable stale word), producing exactly the expected immediate
  assertion and wrong branch/reply. Four lost-take cases suppress the
  lane-to-fabric take only at +9; no simulator assertion is expected,
  but a stale head and missing release must be detected. Exit zero from
  the simulator alone is insufficient. The aggregate replay SHA-256 is
  over concatenated lowercase SHA-256 strings of all 12 simulator texts
  (clean, inverted bit, lost take; each ACK4, NACK4, ACK5, NACK5).
  This checks reproducibility as well as grading events. If it drifts,
  inspect the cause rather than repinning the observed result blindly.

No second physical byte, later stop/restart, arbitrary pauses, owner changes,
other addresses, dynamic SRAM arbitration, write path, post-route, analog
timing or universal proof. No chip bug is inferred from injected faults.
