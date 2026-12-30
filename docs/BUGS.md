# TRIPWIRE bug ledger

The faults of the submitted chip are in [the review of v1.1.0](#pre-submission-review-of-v110-december-24).

This is a historical ledger, including old failed candidates and early rows whose fix column was written as pending. Read the [current baseline](BASELINE.md) and [phase summary](summaries/PHASE3.md) for accepted status. The documented one-unit I2C STOP-recovery limitation remains outside the guarded personality's tested scope; current status/host fixes are adopted and requalified. Do not infer that an old failure is still present solely from its original wording.

Every bug found by any layer, newest at the bottom. Nothing is fixed silently.

| # | Date | Block | Symptom | Root cause | Caught by (check ID) | Now covered by | Fix commit |
|---|---|---|---|---|---|---|---|
| 1 | 2026-09-23 | `test/Makefile` (from the TT cmos5l template) | `gl_test` in gds run 35821375890 fails at elaboration: `Unknown module type: ihp_dff_r` (8 refs, one per counter flop) | In the pinned IHP-Open-PDK (rev 2bbec75), the flip-flop UDPs (`ihp_dff_r`, …) live in `sg13cmos5l_stdcell/verilog/sg13cmos5l_udp.v`, which the template's gate-level source list omits. Upstream template `cmos5l` has the same omission | L8-GL (`gl_test`) | L8-GL in CI, plus `scripts/gl_local.sh` (Yosys netlist on `sg13cmos5l_stdcell_typ_1p20V_25C.lib` + TT Icarus 13): without the UDP line it fails with the same error, with it 4/4 pass | 56a45ce (confirmed by gds run 35824649426, `gl_test` green) |
| 2 | 2026-09-23 | Spec: fabric tap semantics (`ARCHITECTURE.md` §4.3) | A tap that misses two tokens in a row stops seeing new tokens: 5 loads with no take gave 2 drops instead of 4, and the newest token was invisible | `last_seq`/`seq` are 1 bit. After two missed loads, `seq` is back to the tap's `last_seq`, so the new token looks already taken. Blocking subscribers cannot hit this, because the producer waits for them | L1-CHAN (`tools/tripsim/tests/test_fabric.py::test_tap_never_blocks_and_counts_drops`) | Same test; spec rule §14 F4: a counted drop also sets `last_seq := old seq`. An injected revert fails the test | pending (tripsim) |
| 3 | 2026-09-23 | tripsim pin unit: linked TX preload (new in D-011) | SPI controller at SCK periods 50 and 10: the second byte of a transfer read back wrong (bit 7 lost); period 6 passed by luck of timing | When the next byte's token arrived before the previous byte's final SCK fall, the preload and the "next bit on the fall" landed on the same edge, and the fall won | L3-SPI-C (`tools/kernels/tests/test_spi_controller.py::test_spi_controller_mode0`) | Same test at 3 SCK periods; rule §14 P9 (preload only when idle). An injected revert fails 4 tests | pending (tripsim) |
| 4 | 2026-09-23 | Firmware: I2C controller kernel (START sequence) | Every I2C controller test hung at the second START: SCL never started clocking after the START | The kernel made SDA fall, then sent SCL's "WAIT for SDA to fall". When SDA fell first (right after a STOP), the WAIT missed the edge and waited forever. A general rule the kernel broke: arm a WAIT before triggering its edge | L3-I2C-C (`tools/kernels/tests/test_i2c_controller.py`) | Same tests. Kernel now arms SCL's WAIT first; the STOP routine adds bus-free time (tBUF); rule written into §14 P16. Honest note: with tBUF in place, the reversed order no longer fails the current tests (an equivalent injection), so the ordering is kept for robustness, not because a test pins it | pending (tools) |
| 5 | 2026-09-23 | tripsim tooling: `vcd.py` (VCD writer) | sigrok decoded all UART bytes but the last (`TRIPWIRE\x00\xffU` without the final `0xAA`), while our reference decoder saw all of them | The VCD ended one clock after the last *change*. A final steady level (the last stop bit) was never in the file, so sigrok could not sample it | L3-UART (`tools/kernels/tests/test_uart.py::test_uart_tx`, sigrok leg) | Same test. The VCD now ends at the last *observed* clock | pending (tools) |
| 6 | 2026-09-23 | External tool: sigrok 0.5 `ps2` decoder | sigrok decoded device-to-host PS/2 frames as `1c f8 87 4b b0` while the chip and reference agreed on `1c f0 1c 5a 00 ff` | Stock decoder waits for a twelfth CLK fall and consumes the following frame's start | L3-PS2 plus sixteen isolated eleven-clock decoder controls | 2026-11-19: remove the historical recorder-only pulse workaround; pin unmodified upstream71f4514, which finishes at the real final rise. Raw model/RTL/gate evidence is in the Phase3PS2report | resolved in verification tools; upstream source retained |
| 7 | 2026-09-23 | Reference model: PS/2 device (`tools/protomodels/ps2.py`) | Interleaved test: the device never received the host's byte, then (after a first fix) received extra 0xFF bytes | (a) While waiting for bus idle before sending, the model missed the host's inhibit and never treated "CLK high, DATA low" as a request to send. (b) Right after its own ACK it read the bus one step late and saw its own DATA-low as a new request | L3-PS2 (`test_both_directions_interleaved`, `test_host_to_device`) | Same tests: the idle wait aborts on any bus activity, an RTS is recognised whenever idle, and the model yields once after each frame | pending (tools) |
| 8 | 2026-09-23 | Firmware: SWD program (`programs/swd.trw`, before commit) | The transaction after a write got a garbage request/ACK word and the bus had 74 clocks of contention | The lane returned to IDLE while the write's clocks were still running; SWDIO's RX framing kept emitting (echo) words that waited in `L0.I1` and were taken by the next transaction's ACK slot | L3-SWD (`tools/kernels/tests/test_swd.py`, contention counter + ACK checks) | Same tests. `rx_echo=false` plus a framing restart for every phase, so no stale word reaches the lane. Injected reverts (echo kept; no ACK restart; no WAIT before releasing SWDIO) each fail the tests | pending (programs) |
| 9 | 2026-09-23 | Test design: SAMPLE unit test | `test_sample_reads_pin_a_at_timed_points` got 0b110 instead of 0b101 | My waveform put the first sample (about clock 23) inside the low region; the model was right | L1-PIN (the test itself) | Waveform fixed so each sample lands mid-level | pending (tools) |
| 10 | 2026-09-23 | Test harness: `test_can.py` | Every CAN test lost the last frame on our side; L1 stalled with OVERRUN set | The test host never read HOST_OUT; the 16-deep host FIFO filled and back-pressure stopped the lane | L3-CAN (the tests themselves) | The harness reads HOST_OUT every clock, like a real host | pending (tools) |
| 11 | 2026-09-23 | Firmware design: CAN program (before commit) | A frame after one of ours was cut to 34 bits | L1's `FRAME` for our own frame waited behind TX tokens in L0's output register and arrived during the next frame, where it applied as "current" | L3-CAN (`test_we_send_reference_receives`) | `FRAME` [11] "next frame" vs current; a late current `FRAME` only sets LATE (§14 P24); program order (header first, the rest after the start event) | pending (programs, tripsim) |
| 12 | 2026-09-23 | Firmware design: CAN program (before commit) | Arbitration test: the reference's frame, received while ours was pending, was not ACKed and never terminated | While our frame waited for the bus, L0's output register held our next TX token, which the unit could not take; L1's FRAME/ACK commands queued behind it | L3-CAN (`test_arbitration_lost_then_retry`) | The unit emits "our frame started" (EVENT `0x9001`); L0 sends only the first token before it. The ACK became a queue-bypassing one-bit override (§14 P26) | pending (programs, tripsim) |
| 13 | 2026-09-23 | Firmware: CAN program (before commit) | Our frame never went past its header | A slot tested f1 right after the CMPM that wrote it; while f1 was pending, a flag-free "any TX result" slot fired first and consumed the start event | L3-CAN | The events carry "started" in data[0], tested with `head0`; no flag round trip | pending (programs) |
| 14 | 2026-09-23 | Reference model: CAN node (`tools/protomodels/can.py`) | The reference reported "no ACK" for a frame whose CRC ended in 5 equal bits, although we ACKed in the right slot (sigrok: "ACK slot: ACK") | Its TX inserted the stuff bit after the CRC, but its RX counted that stuff bit as the CRC delimiter | L3-CAN (`test_ack_lands_in_the_slot_after_a_stuff_bit_following_the_crc`) + sigrok | Same test | pending (tools) |
| 15 | 2026-09-23 | tripsim BITSYNC (`bitsync.py`, before commit) | Found by mutation review: removing the post-CRC stuff check changed no test | The ACK override was armed by any sample, so after a CRC ending in 5 equal bits it would have been armed by the stuff bit, putting our ACK in the CRC delimiter | Mutation review (L1) | The override is armed only by non-stuff samples (§14 P26); #14's scenario at two loop delays; both mutations now fail 2 tests | pending (tripsim) |
| 16 | 2026-09-23 | External tool: sigrok 0.5 `dmx512` decoder | sigrok lost byte alignment on our DMX output and never found the second packet | (a) Its last sample of a slot falls exactly on the end of the 2nd stop bit, so a legal zero MARK-between-frames (or a BREAK right after a slot) misaligns it; (b) a stop-bit error at bit 10 sets "find break" and is overwritten by "next frame" in the same step, so it only looks for a BREAK after 512 slots | L3-DMX (sigrok leg) | Our reference decoder checks zero MTBF/MTBP; the sigrok leg uses STOPS = 3 and MTBP = 20 µs and checks the first packet | n/a (external) |
| 17 | 2026-09-23 | tripc: routine worst-case bound | The LIN receive routine (69 words) was reported as 5 steps | The bound followed the straight-line path and stopped at the first RET, so early returns hid longer paths | Review of the tripc report | `test_routine_bound_is_the_longest_path_not_the_first_ret`; the bound is now the longest path through the branch graph | pending (tools) |
| 18 | 2026-09-23 | Firmware: servo program | A 19.5 ms or 20.25 ms frame when the host changed the width | The frame routine read the width twice, once for the high time and once for the rest of the 20 ms, and the host could change it in between (the routine waits on the unit for a whole frame) | L3-SERVO (`test_servo_widths_and_period`, period set) | One copy per frame; same test | pending (programs) |
| 19 | 2026-09-23 | Firmware: IR NEC program | Back-to-back frames merged the next leader mark into the stop mark; then a 108.56 ms period | No gap between frames; then padding computed from a 67.5 ms frame that is really 68.0625 ms with the final mark | L3-IR (reference decoder + period check) | Pads to exactly 108 ms; the test checks the period to the clock | pending (programs) |
| 20 | 2026-09-23 | Firmware: CAN program | Error-state reports of 0x9000 ("state" = the FRAME constant) | A slot loaded the next unit token into r1 while the previous routine still used r1 and then overwrote it | L3-CAN-ERR (state sequence) | Slots that load a routine's register wait for rb == 0 (all four in L1) | pending (programs) |
| 21 | 2026-09-23 | Firmware: CAN program | TEC never went down after an ACKed frame; bus-off not reached | The ACK result's level bit was tested with `shr 14` while bit 15 (the status marker) is also set | L3-CAN-ERR (bus-off test) | `(r1 >> 14) & 1`; same test | pending (programs) |
| 22 | 2026-09-23 | tripc: `ld`/`st` | `ld r2, r3, SETUP + 1` loaded offset 16 | Only the first token of the offset expression was evaluated; the rest was silently dropped | L3-USB (setup request never recognised) | `test_ld_st_offset_is_a_whole_expression` | pending (tools) |
| 23 | 2026-09-23 | Firmware: LIN program (before commit) | The next header was sent during the responder's answer | LIN is schedule based: the commander must keep each frame slot; the first version did not | L3-LIN | Slots paced in the pin unit by a delayed no-change LEVEL at the end of each slot (table from LIN's 1.4 x rule) | pending (programs) |
| 24 | 2026-09-23 | Reference model: I2S ADC | Received ADC words one bit late | The model looked for a WS change on the SCK fall; the Philips spec latches WS on the rise (the controller changes it just after the fall) | L3-I2S (loopback was right, ADC wrong) | Model latches WS on the rise | pending (tools) |
| 25 | 2026-09-23 | tripsim BITSYNC (before commit) | HDLC: a spurious abort after each frame; our first TX bit 3 clocks long | (a) After a closing flag the idle ones were counted as an abort of the held-back bits; (b) the hard sync on the echo of our own first bit restarted the bit | L3-HDLC | Abort only for a frame with committed bits; an own-echo start keeps our timing (§14 P21, P27) | pending (tripsim) |
| 26 | 2026-09-23 | tripsim BITSYNC (before commit) | USB packets cut after 11 bits | "Bus idle ends the frame" fired on NRZI 1s (runs of the idle level) | L3-USB | With DELIM = se0 only SE0 ends a frame (§14 P29) | pending (tripsim) |
| 27 | 2026-09-23 | tripsim BITSYNC (before commit) | A 1-bit release before our EOP | Processing the SE0 marker left that bit released; the SE0 items went out one bit later | L3-USB (timeline) | SE0/J items are driven in the same bit (after a due stuff bit) | pending (tripsim) |
| 28 | 2026-09-23 | Firmware: USB program (before commit) | SYNC/PID bytes stored as setup bytes; wrong clamps; wrong CRC-5 of a new address | `ltu` sets RZ when A < B: three branches were inverted; a `shr` between a test and its branch overwrote RZ | L3-USB | Same tests (GET_DESCRIPTOR at the new address) | pending (programs) |
| 29 | 2026-09-23 | tripsim BITSYNC (before commit) | sigrok decoded our USB data packets shifted (`92 04 20 ...`) while our host model accepted them | The unit resynced to the echo of its own transitions (the own-edge rule only covered the dominant level), stretching bits by up to SJW; our host model re-anchors on every edge and hid it | L3-USB sigrok leg (an independent oracle) | Never resync on an edge to the level we drive (§14 P22); the sigrok leg now checks every payload byte | pending (tripsim) |
| 30 | 2026-09-23 | External tool: sigrok 0.5 `can` decoder | After a remote frame with DLC > 0 (11- or 29-bit) sigrok read "ACK slot: NACK" and lost sync | It treats a remote frame's DLC as a data length | L3-CAN-ERR (sigrok leg) | The sigrok leg uses DLC 0 for remote frames; `test_remote_frames_with_a_dlc` checks the rest with the reference node | n/a (external) |
| 31 | 2026-09-23 | Reference model: CAN node (first version) | Error flags and ACK errors missing; stuffing after the CRC not handled | Written for part A without error frames | L3-CAN-ERR | Rewritten from the Bosch spec with part B, error flags and retransmission | pending (tools) |
| 32 | 2026-09-24 | tripsim lane: CALL with an output DST | (latent; no program emits it) A CALL slot with DST = O0/O1 would wait for that output and reserve it forever, since CALL's EXEC never loads it | EVAL treated every O0/O1 DST alike; the spec did not say what CALL does with DST | Spec review of R1 gap G6 (D-033) | §14 L10; `test_lane.py::test_call_ignores_dst` | pending (tripsim) |
| 33 | 2026-09-24 | tripc loader | (latent in the model) After loading a program with fewer than 12 slots, the unused slots keep whatever the latches held; on silicon, after power-up or a previous program, they could fire | `tripc.load` wrote only the compiled slots; the model's slots start with V = 0, which hid it | Spec review of R1 gap G7 (D-033) | §14 H1; `test_tripc.py::test_load_writes_every_slot` | pending (tripc) |
| 34 | 2026-09-24 | R1 spike lane (`spikes/r1_lane/trw_lane.v`) | (latent; no program emits these) (a) A slot with KT = 1 and ASRC not I0/I1 emitted the tag latched from an input head instead of OT. (b) A CALL slot with DST = O0/O1 waited for that output, reserved it at EVAL and loaded it at EXEC; with DFE = 1 it set PEND and wrote f[DF] (R = 0) | The spike's own answers to spec gap G6. §14 L8 and L10 (D-033) later fixed the rules: KT applies only when A is an input; CALL ignores DST and DFE. (b) is the spike's twin of the model's BUGS #32 | Spec review of R1 gap G6 (D-033), then checking the spike against L8/L10 | `tb_r1_lane.v`, run by `run_r1.sh`: KT with A = I0 and OT = ERR keeps DATA; KT with A = zero gives OT = EVENT. A CALL with DST = O0 while O0 holds an untaken byte, and DFE on f0 = 1: it must fire; O0 is unchanged; resv and PEND stay 0 in its own EXEC clock; f0 stays 1. Each of the 5 L10 guards removed alone, and the old KT rule, makes the tb fail. The tb also checks H1: no activity while halted (a lane ignoring RUN fails it) | pending (spikes) |
| 35 | 2026-09-24 | tripsim pin unit (`pinunit.py` `_emit`) | (latent; no program hits it) A SAMPLE command whose word completes in the same clock as a LINKED_RX word, or as an EVENT, crashes the model: `U0.rx: two loads in one clock` (for example SAMPLE delays 5, 11, 17 with pin B toggling every 3 clocks) | `_emit` checks `free()` (registered state) but not whether this clock already loaded, so the second word calls `load()` again. The spec (§14 P19: "both words are emitted") promises something a depth-1 producer cannot do | §14 second-person review, scratch probe (D-035 G15) | §14 P19 (D-035 F); `test_semantics.py` (one RX load per clock) | pending (tripsim, D-035) |
| 36 | 2026-09-24 | tripsim pin unit (`_shift_rx`, §14 P15) | (latent; pin C is only used with linked modes today) SHIFT_RX with pin C: a deselect in the middle of a word stops the receiver permanently. Two later full frames gave no tokens; without the deselect all words arrive | Deselect clears `_rx_bits` but leaves `_rx = "shift"` with the old `t0`. Sample i = 0 is then due in the past, and `now == …` never matches again | §14 second-person review, scratch probe with a control run (D-035 G16) | §14 P15 (D-035 G); `test_semantics.py` (deselect re-arms SHIFT_RX) | pending (tripsim, D-035) |
| 37 | 2026-09-24 | tripsim pin unit (`pad_drive`) | (latent; no program combines them) With CARRIER > 0 and C_OE, a deselected unit still drives pin A (OE = 1) while its level is active; without the carrier it correctly releases (OE = 0) | The carrier branch returns before the C_OE check | §14 second-person review, scratch probe with a control run (D-035 G17) | §14 P15 (D-035 H); `test_semantics.py` (C_OE checked before the carrier) | pending (tripsim, D-035) |
| 38 | 2026-09-24 | tripsim BITSYNC (`accept`, `SETN` rx) | (latent; no program sends n > 16) `SETN` rx with n = 17–31 set a 17–31-bit RX word, so a word could exceed 16 bits | BITSYNC used `(arg & 0x1F) or 16`, not the pin unit's rule (n = 0 or 17–31 means 16) | Line-by-line pass over §14 P20–P29 (D-035 outcome) | §14 P4; `test_semantics.py::test_bitsync_setn_rx_out_of_range_means_16` | pending (tripsim) |
| 39 | 2026-09-24 | tripsim BITSYNC (flag close, SE0 end) | (latent; no test checked it) A frame-end EVENT from a closing flag (DELIM = flag) or from SE0 (DELIM = se0) had data[14] = 0 even for our own frame | Only the `FRAME n` path added `own << 14`; P24 says every frame-end EVENT carries it | Line-by-line pass over §14 P20–P29 (D-035 outcome) | §14 P24; `test_semantics.py::test_bitsync_frame_end_event_carries_own_bit` | pending (tripsim) |
| 40 | 2026-09-25 | `tools/gen/gen.py` (new Verilog output for `pin_config`) | The first generated `trw_defs.vh` defined `TRW_PC_ORDER_LSB` twice: as the ORDER field's bit position (5) and as the enum code of ORDER = lsb (0). The later define won silently, so RTL taking the field position would have read bit 0 (TXMODE) as ORDER | Field positions (`_LSB`/`_MSB`) and enum codes shared one name space, and ORDER's values are named `lsb`/`msb` | L0-GEN (`tools/gen/tests/test_gen.py::test_verilog_pin_config_matches_the_spec`), before any RTL used it | Enum codes are now `TRW_PCE_<FIELD>_<VALUE>`; the generator rejects any duplicate define (`test_colliding_verilog_defines_are_rejected`) | pending (this session) |
| 41 | 2026-09-26 | tripsim pin unit (SHIFT_RX with the event generator) | (latent; no program has an edge event on a SHIFT_RX pin mid-word) When an edge event on the RX pin fell in the same clock as a SHIFT_RX sample, that word was never emitted | The model skipped a sample in an event clock (old §14 P8 wording). SHIFT_RX matches each sample time exactly, so a skipped sample stalled it for good | RTL gap review (P-G12, `docs/reports/PIN_UNIT_RTL.md` §6) | `test_semantics.py::test_p38_a_sample_in_an_event_clock_still_counts` (one edge swept across 9 positions; the old behaviour, injected, loses the word); rule P38 (the sample enters framing) | pending (this session) |
| 42 | 2026-09-26 | tripsim pin unit (linked TX with TX_PRELOAD) | (latent) A TX_EDGE in the clock right after a preload put bit 1 on the same edge as bit 0, so bit 0 was never on the pad | The preload's bit 0 is due at edge n + 1, and a linked shift seen in clock n + 1 also acts at edge n + 1; the shift won | RTL gap review (P-G9) while writing its test | `test_semantics.py::test_p36_the_preload_clock_edge_is_used_by_the_preload` (10 alignments); rule P36 (edges in clocks n and n + 1 belong to the preload) | pending (this session) |
| 43 | 2026-09-26 | tripsim pin unit (CLKGEN) | (latent) With a PERIOD odd in 1/256 clock, every period came out 1/256 clock short, so a long burst drifted | Each half was `PERIOD // 2` in 1/256 units | RTL gap review (P-G4) | `test_semantics.py::test_p33_clkgen_odd_period_does_not_drift`; rule P33 (edges exact to 1/512) | pending (this session) |
| 44 | 2026-09-26 | R4 spike host SPI stub (`spikes/r4_floorplan/overlay/src/r4_host.v`) | Every host write went to the wrong address: the pin-unit block writes landed on the RUN register (lanes ran, pin units went live half-configured, IRQ read X) | At the last address bit the address was built as `{sin[7:0], nxt[7:0]}`, but `nxt` already holds both address bytes | R4 local RTL suite (`spikes/r4_floorplan/check_local.sh`), before any push | The same suite (5 tests: SRAM, lane forward, UART TX, event, routine), on RTL and on the Yosys gate-level netlist | pending (this session) |
| 45 | 2026-09-27 | R1 spike lane (`spikes/r1_lane/trw_lane.v`), carried into `src/trw_lane.v` | (latent) A slot with `BSEL = 3` got B = 0; §14 L12 (D-035 A) says reserved code 3 means imm, so model and RTL would diverge on any random slot | The spike predates L12: its `case` had a `default: alu_b = 0` | Review of the spike against D-035 while moving the lane to `src/` | L1 lane `test_eval_ready_and_priority` (random BSEL 3); `test_internal/lane/mutate.sh` "L12: BSEL 3 reads 0" | pending (this session) |
| 46 | 2026-09-27 | R1 spike lane, carried into `src/trw_lane.v` | (latent) Routine `GETT` returned the time at the step's EXEC, one clock later than §14 R3 (D-035 B): the time latched at the step's EVAL | The spike read `time_now` at EXEC; R3's EVAL rule came later | Same review | L1 lane `test_routine_steps` (GETT value against the EVAL clock's time); mutant "R3: GETT reads the time at EXEC" | pending (this session) |
| 47 | 2026-09-27 | Host SPI engine (R4 stub `r4_host.v`, carried into `src/trw_spi.v` / `trw_host.v`) | Reading any word just before HOST_OUT (e.g. the status word at 0x6004, one word) took the HOST_OUT token, although the host never read it: the token was lost | The engine prefetches the next address at the end of every word so it can shift it out at once; the side effect was tied to that load (`rd_ack`), not to the word being shifted out | L1-HOST `test_host_in_and_out` (a status read must not take the token), first run | `trw_spi` `rd_done`, `trw_host` takes at `rd_done`; the same test and mutant "BUGS #47" in `test_internal/host/mutate.sh`. The R4 branch still has the stub's behaviour (its tests never read 0x6004 alone) | pending (this session) |
| 48 | 2026-09-27 | Host (`src/trw_host.v`) | A burst read of host_status then host_out (the one-transaction poll) lost tokens: a UART byte after a framing error, and I2C ACK bits that arrived right after a command | The status word is loaded first and the data word 128 clocks later; a token arriving in between was taken (it was there at the data load) although the status the host saw said there was none, so the host discarded the data | L3 on the chip RTL (`test_internal/chip/test_l3.py`, UART RX and I2C controller), first run | After a host_status word in the same burst, host_out is taken only if that status showed a token; L1-HOST `test_status_then_data_burst` and mutant "BUGS #48" | pending (this session) |
| 49 | 2026-09-27 | Host (`src/trw_host.v`) | A host that only single-steps (STEP, never RUN) left the pin units off the fabric: `live` stayed 0, so a unit took no TX token and loaded no producer | D-041 B says units are live after the first RUN *or STEP*; the host set `live` only on a RUN write | Review while writing the handoff (`docs/HANDOFF.md`) | L1-HOST `test_step_makes_units_live` (a STEP of a halted lane sets it, a STEP of no lane does not) and mutant "BUGS #49" | pending (this session) |
| 50 | 2026-09-28 | Host (`src/trw_host.v`) | At any unit count other than 6 (the protocol floor's 4), Verilator warned about widths in the IRQ status and the unit-flags readback. The flags readback indexed the units with a fixed 3-bit select | Both expressions were written for exactly 6 units, although the chip takes its counts from the spec (D-047) | Verilator `-Wall` of the chip at the floor's counts, preparing R4 run 6 | The IRQ bits come from a generate loop over the unit count, the readback from a loop. Lint is clean at 3/6 and at 2/4, and the chip tests pass at both (10/10) | pending (this session) |
| 51 | 2026-09-28 | BITSYNC engine (`src/trw_pin_bs.v`) | Chip pre-layout STA after B2c: slow −9.80 ns, typ only +0.84 ns (D-047: +4.94 / +10.36) | The engine's bit-clock sums (the phase error, the SJW limit, the resynced boundary, the sample time: four 25-bit sums and compares in series) all came after the sensed pin. That pin can come straight from a uo pad (P7), so a unit's TX register reached a fabric drop counter through the whole chain in one clock | `synth/chip/run_chip.sh` (OpenSTA, typ and slow), preparing R4 run 6 | Every sum is computed from registered state and the edge terms only select (the same for the CRC comparisons and the idle count). The chip is +7.65 typ / +0.87 slow; the same 52 tests and 30 mutants pass. `run_chip.sh` reports the worst path (not in CI) | pending (this session) |
| 52 | 2026-09-28 | Tests (`test_internal/chan/tb_chan.v`, `test_internal/host/`, `tools/gen/tests/test_gen.py`, `tools/host/tests/test_host.py`, `tools/tripc/tests/test_tripc.py`) | On the R4 branch (spec at 2 lanes, 4 units) CI `unit` and `rtl` failed: L1-CHAN 7/7, L1-HOST 1/7 (then 2/7), 4 pytest cases | The harnesses were written for the spec's 3 lanes / 6 units / 13 ports: fixed port widths in `tb_chan.v`, fixed parameters in `tb_host.v`, and lane 2 / unit 4 / sel 7 in the tests, although the RTL takes its counts from the spec (D-047) | CI on `spike/r4-floorplan` (`unit` run 36384571161) | The harnesses read the counts from `trw_defs.vh` / `tripwire_spec.py` and the tests use the last lane and unit; they pass at 3/6 and at 2/4 under Icarus and Verilator. The seven `tools/tripsim/tests/test_pinregs.py` cases derive full/lean units from generated `PIN_UNIT_FEATURES`; this model suite passes at the frozen 3/6 shape. A focused construction test and fixed-count revert mutations confirm `Chip` defaults follow generated lane/unit counts. The team has not selected the final budget/count shape. | pending (team count decision; this session's model check) |
| 53 | 2026-09-28 | tripsim BITSYNC event/output arbitration (`tools/tripsim/pinunit.py`, `bitsync.py`) | Enabling the P8 event generator in BITSYNC could request two loads from the RX producer in one clock when a BITSYNC output was waiting | BITSYNC drained its wait register based on registered producer availability but did not check for a same-clock `_load` already requested by the higher-priority P8 event | `tools/tripsim/tests/test_semantics.py::test_p8_event_generator_runs_in_bitsync_and_wins_same_clock_load` (first run raised `RuntimeError: U0.rx: two loads in one clock`) | The same focused test checks that P8's EVENT loads first and the BITSYNC output remains waiting; BITSYNC drains only when the producer has no same-clock pending load | fixed in this session |

| 54 | 2026-09-30 | External flow: LibreLane 3.1.0.dev3 OpenROAD thread selection | R4 hardening logs repeatedly report `Invalid thread number specification: None`; the archived preceding run's routing process averaged about one CPU core, and the current run timed out after about 5 h 9 min of detailed routing | `OpenROADStep.get_command` applies `str` to the optional `OPENROAD_THREADS` value before testing its fallback. `str(None)` is nonempty, so the generated command is `openroad -threads None`. OpenROAD retains its current thread count on invalid input; its default is one. This explains the invalid argument, but does not establish that threading caused the longer route iteration sequence | R4 GDS log audit: run 36656975727; run 36605194167 archived `44-openroad-detailedrouting/COMMANDS` and `openroad-detailedrouting.process_stats.json`; upstream LibreLane 3.1.0.dev3 source | Open: explicit valid thread count A/B and runtime/signoff checks proposed; no fix or automated coverage yet | open (upstream flow issue; workaround untested) |
| 55 | 2026-10-01 | Firmware: WS2812 (`programs/ws2812.trw`) | Candidate chip output had gaps/invalid low phases between LED bits when the host streamed the documented byte tokens; the model test passed because it preloaded input without host-SPI timing | One host token per 8 output bits, at nominal timing, demanded a sustained input rate beyond the 6.25 MHz host SPI path. The slower 12-bit-token path also needed legal upper-tolerance bit periods to keep its queue filled | L3-WS2812 (`test_internal/chip/test_l3.py::test_l3_ws2812_tx`) against candidate RTL, with actual host SPI traffic | Firmware packs each LED's 24 GRB bits into two 12-bit length-in-token words and lengthens the bit period within the reference decoder's datasheet limits; candidate pad waveform passes the reference decoder under Icarus and Verilator. Updated model test uses the same token format | pending (firmware/test/docs; this session) |
| 56 | 2026-10-02 | Test harness: reduced-shape candidate program loader (`test_internal/chip/test_l3.py`) | L3 I2S on the 2-lane/4-unit R4 RTL produced no BCLK; the lane received no routed host samples because the test loader encoded connections with frozen 3-lane/6-unit selectors | `chiplib.load` used the main `tripwire_spec.py` logical fabric map when the simulator was compiling the reduced R4 source tree | Focused candidate I2S full-duplex test against RTL, which observed no BCLK and no decoded words | Optional `TRIPWIRE_SPEC_FILE` map adapter encodes consumer/source selectors from the candidate's generated logical map. The complete 12-case candidate L3 module passes with the adapter under Icarus and Verilator | fixed in this session; CI sigrok and hardened-netlist checks remain |
| 57 | 2026-10-02 | Timing-analysis helpers (`synth/chip/sta_chip.tcl`, `spikes/r4_floorplan/sta.tcl`, `synth/pin/sta_pin.tcl`) | Pre-layout chip STA reported the SRAM-to-flop path as worst while omitting legal pin-configuration-latch-to-state paths | `set_false_path -from $latches` excluded every latch output, based on the superseded assumption that pin configuration is static once lanes run; D-066 permits config writes after units become live | D-066 audit and same-netlist OpenSTA comparison on candidate `3393eea9a58c5cad9077cc360a8515d0e5ec8284` | Removed the latch-output false path from all three helpers. Exact-candidate pre-layout STA now reports U0 config word 0 bit 1 → U0 TX `eq[14]` as the worst slow-corner flop path (+3.344 ns slack); the old whole-chip helper hid it and reported the SRAM path (+4.828 ns). `synth/pin` now runs only with pin-configuration latch outputs timed | fixed in this session; pre-layout result only, routed timing remains required |
| 58 | 2026-10-02 | Firmware: IR NEC decoder (`programs/ir_nec.trw`) | A single valid NEC repeat waveform could emit a spurious EVENT before its leader and then the expected EVENT; simulator behavior differed | The decoder read stale SRAM scratch words 240–243 without initializing its last-edge time, bit accumulator, count, or leader flag; Icarus exposed nonzero startup state that Verilator happened to initialize as zero | Candidate RTL L3 IR repeat test under Icarus and Verilator | L1 BOOT state calls `clear_decoder` to zero all four scratch words before accepting pin edges; L3 test checks quiet idle and exactly one EVENT for one repeat code | fixed in this session; Icarus, Verilator and tripsim IR RX regressions pass |
| 59 | 2026-10-03 | L3 sigrok assertions (`test_internal/chip/test_l3.py`) | The expanded unit and hardened-netlist L3 runs failed 1-Wire and LIN cases after their protocol reference checks passed | The 1-Wire test expected ROM bytes in the sigrok network annotation, which reports the READ ROM command but not slave data; the LIN test compared the displayed six-bit frame ID with the parity-protected ID | Unit run 37103768779 (Icarus and Verilator JUnit artifacts) and hardened-netlist run 37101678657 | The 1-Wire reference device checks all eight ROM bytes and CRC while sigrok checks the command; LIN's responder/reference assertions check the protected ID and data while sigrok checks the displayed frame ID, parity status and checksum. Focused direct RTL tests pass on both simulators; expanded hardened-netlist run 37144286224 passes 22/22, including both cases, with CI sigrok installed; main unit 37145661022 passes | fixed; CI reruns passed |

| 60 | 2026-10-03 | Post-GRT timing diagnostic workflow | Run 37166808611 continued into DetailedRouting and produced fresh STA metrics only for fast despite loading three corners | `--to OpenROAD.STAMidPNR` names an earlier repeated STA instance before the selected start; pinned `sta/corner.tcl` reports only the first corner per process | Uploaded run 37166808611 COMMANDS, config, reports and fresh metrics; pinned LibreLane 3.1.0.dev3 sequential flow and STA source | Replaced range selection with explicit one-step flows; six single-corner before/after STA processes, explicit four threads, fresh WS/WNS/TNS requirements. Three orchestration/evidence regression cases pass in `scripts/ci/test_postgrt_timing.py` | fixed; matched corner screen 37182963688 passed |

| 61 | 2026-10-04 | Timing diagnostic helper | Run 37176270000 fails before STA with `Invalid value for --force-run-dir: Directory does not exist` | Helper created only the parent output directory; pinned LibreLane validates each run directory before starting | Job 111359406575 log | Create each run directory before subprocess invocation; mocked CLI now asserts it exists; all three regression cases pass | fixed; matched corner screen 37182963688 passed |

| 62 | 2026-10-04 | Timing diagnostic config metadata | Run 37182661906 stops before STA: refusing to convert DIE_AREA string to list | Helper forced metadata version 2 onto legacy config_merged.json, whose absent metadata defaults to version 1 | Job 111378185706 log and pinned LibreLane config loader | Preserve the source metadata version (default 1) when selecting one-step flow; regression fixture includes the real legacy DIE_AREA shape and asserts preservation; three tests pass | fixed; matched corner screen 37182963688 passed |

| 63 | 2026-10-04 | Diagnostic timing view / latch departure | PnR slow STA appears positive while the same checkpoint/path is negative under signoff constraints | Setup-to-latch-data masking also changes departure/borrowing of paths starting at those latches: +0.853715 vs −2.249214 ns on _49012_→_47080_, with 3.103180 ns time given to startpoint under signoff | Matched post-antenna runs 37183579900 and 37183581129, fresh slow max.rpt | Explicit signoff-view screen reveals the failing paths; zero-margin signoff-aware repair experiment prepared to avoid the D-032 positive-margin stall | open physical timing issue; diagnosis established, repair unmeasured |

| 64 | 2026-10-04 | Local-resource diagnostic wrapper | Region repair 37220414494 reaches clean antenna checks but aborts its reservation guard before post-antenna STA | Pinned antenna_repair.tcl calls repair_antennas directly; its internal reroutes do not invoke the Tcl global_route hook. The wrapper therefore did not explicitly reapply the region setting at antenna repair | Job 111489440245 log, pinned antenna_repair.tcl, missing wrapper marker | Wrap repair_antennas as well as global_route; Tcl execution test now calls the actual antenna entry command and checks region reservation occurs first with unchanged arguments | fixed e0c4e00; corrected diagnostic 37221292614 passed orchestration (slow timing remains open) |

| 65 | 2026-10-05 | Final routed-netlist L3 validator | Run 37375683211 stops before simulation with KeyError PL_OPTIMIZE_MIRRORING | DRT resolved config omits placement-only variables; validator tried to read repair mirroring policy from DRT instead of saved repair config | Job 111983700891 log and downloaded configs | Read mirroring policy from saved repair config; keep routing clock/adjustment/state validation against DRT config. Corrected validator executed successfully on actual downloaded artifact and recorded matching SHA256 | fixed; routed L3 37376481257 passed 22/22 |

| 66 | 2026-10-05 | Critical-branch OpenROAD wrapper | Run 37380322860 aborts before physical repair with `awk: command not found` | The pinned LibreLane container omits awk; local hook tests inherited the host PATH and masked the extra dependency | Job 112000338612 log, wrapper line 31 | Replace script scanning/insertion with Bash built-ins. Hook tests now expose only bash/Tcl/basename/mktemp/cat, explicitly verify awk is absent, and check read→split→legalize→route ordering and missing/duplicate-read rejection. All 27 helper checks pass | fixed; corrected branch repair 37381107529 passed |

| 67 | 2026-10-05 | Cached-input measurement prototype | Yosys rejects hierarchical generated clock reference despite Icarus simulation passing | Generated-block clock reference is not portable through Yosys elaboration under default_nettype none | Whole-chip Yosys hierarchy/proc/check | Export each existing gated clock onto a module-local word_gclk vector; mask storage uses that vector. Whole-chip Yosys checks, exhaustive four-mode bench, five chip tests and L2 pass after correction | fixed in isolated prototype |

| 68 | 2026-10-06 | Local timing-prototype verifier fixtures | New L2 harness cannot import tripsim.lockstep | Frozen hardware archive also supplied old model tools, while tests came from current HEAD | First isolated L2 executions failed before simulation | Archive frozen src/spec/programs but current independent model tools and test fixtures; all three fresh2048-clock L2 comparisons pass | fixed locally |

| 69 | 2026-10-06 | Local timing-prototype proof runner | Yosys cannot open trw_assert.vh | Quotes embedded in the concatenated -I option are treated literally | First reusable verifier proof attempt | Run Yosys from the isolated trial directory with -Isrc and relative source paths; fresh resync proof passes even with spaces in the output directory, fresh fabric proofs pass all six counts | fixed locally |

| 70 | 2026-10-06 | Global2ns diagnostic repair-margin trial | setup-margin screen37504890339 times out after80min; baseline passes | Global positive target drives repeated repair of zero-slack endpoints; iterations813–821 retain WNS0 and+0.0% area change. Borrowing-latch limitation is suspected from D-032; exact endpoint mapping remains to audit | Completed workflow failure log | Existing80min step cap bounds runtime. Do not repeat or promote this global-margin trial; use baseline0margin and verified cone changes pending physical evidence | failed experiment; endpoint audit pending |

| 71 | 2026-10-06 | Prepared routing-source fingerprint guard | Downstream artifact verification would reject missing SRAM macro files | New fingerprints cover tracked macro views, but the old route upload included only runs/src/info | Real source-artifact rehearsal exposes absent macro/README.md | Route artifact now uploads macro/**; regression checks actual upload paths and rejects missing fingerprinted macro files.77helper tests pass | fixed before launch |

| 72 | 2026-10-06 | Local timing-prototype resource tables | New frozen2/4 chip trial fails host/lane forwarding with HOST_OUT empty | Verifier archives current HEAD tools including generated3/6 Python resource tables alongside frozen2/4 RTL/spec | First bs-load-flat chip simulation; tables list13sources while frozen fabric uses9 | Regenerate only Python tables using the independent encoding generator and the archived frozen specification before simulation; all three corrected trials pass21bit-clock tests,5chip tests and2048L2 clocks; resource-table regression and81helper checks pass | fixed locally |

Note on #1: gate-level simulation also needs Tiny Tapeout's Icarus 13 build, which is what CI installs. Stock Icarus 12 leaves the cell models' `delayed_*` timing-check nets undriven, so every flop reads X. Use the TT build for any local gate-level run.

| 73 | 2026-10-06 | Frozen-candidate standalone pin harness | RX timer trial passes RX tests but two carrier tests read X at a_out | Current tb_pin connects the older main interface and omits frozen R4's cached carrier_active output/input | L1 pin RX/full-feature trial: 18/20 pass, two carrier failures | Opt-in CACHED_CARRIER=1 connects cfg output to unit input; reusable verifier selects it for matching source interface. Main default-interface control and frozen RX/full-feature trial both pass 20/20 | 64fa661; no synthesis RTL changed by fixture fix |

| 74 | 2026-10-07 | Banked-selector timing screen | New variant passes patch application but aborts before synthesis | Variant added to workflow/patch mapping but omitted from rtl_grt_screen timing-placement allowlist | Run37668189723 banked job: Unknown timing screen variant | Add variant to accepted/timing-driven sets; test_rtl_grt_screen checks timing placement and zero setup margin | Local helper tests; corrected screen pending |

| 75 | 2026-10-07 | SRAM repair-only source config guard | Repair-only workflow aborts before physical mutation with KeyError PL_TARGET_DENSITY_PCT | Resizer step config omits placement-only density key; guard read wrong scope | Run37689090398 | Validate density/timing-placement in base and actual global-placement configs, retain repair clock/routing/mirroring/SDC checks; seven scope/negative tests and actual artifact audit pass | Local224 helpers; corrected run pending |

| 76 | 2026-10-07 | Repair-only OpenROAD wrapper delegation | Corrected run aborts before STA: companion wrapper not found | LibreLane runtime PATH excludes /usr/local/bin; companion was invoked by bare name | Run37689746190 first STA step | Resolve companion relative to installed wrapper; test with install directory absent from PATH; container wrapper smoke added | Local225 helpers; corrected run pending |

| 77 | 2026-10-08 | One-cell ECO logical-change guard | NOR2 screen37730917594 completes resize/legalization/zero-overflow GRT but aborts before antenna/STA | Source antenna repair exports ODB/DEF while inherited NL omits92 existing antenna cells; fresh ECO export materializes them and strict comparison mistakes them for new changes | Artifact11529811539:92added antennanp cells,0removed,1intended masterchange | Export source ODB netlist before ECO; validate inherited/source difference is exactly92 antenna cells with existing cells unchanged, then require exact one-master-only change between fresh before/after exports. Reject changed antenna wiring/count/type and missing snapshot |234helpers pass; corrected physical run pending |

| 78 | 2026-10-08 | NOR2 antenna follow-up | Run37733684248 stops after antenna repair, before fresh STA | Incremental antenna rerouting does not emit the full congestion table required by the screen guard | Missing fresh global routing congestion report | Explicit full global routing after diode repair, before parasitic estimation/export; retain zero-overflow report validation and subsequent independent antenna and all-corner timing checks. Wrapper rejects missing or duplicate insertion points | Local helper tests pass; physical rerun pending |

| 79 | 2026-10-08 | NOR2 post-repair audit | Screen37735461986 passes timing but fails47 antenna nets/52 pins | Full rerouting added for congestion reporting discards antenna-repaired geometry: repair reports0 violations before reroute | Job113173859710:42 initial violations,28 jumpers,36 diodes,0 repaired violations; final antenna gate47/52 | Remove audit reroute; set GRT_ALLOW_CONGESTION=false for antenna flow, assert policy before/after repair, require completion evidence and independent final antenna/STA checks |240 helper tests pass; physical rerun pending |

| 80 | 2026-10-08 | Exploratory local cell-sizing STA | Unsupported o21ai_2/xor2_2 trials appear to improve timing | OpenSTA creates black-box cells for missing library masters without a failing process exit | Review of trial logs reveals module not found warnings | Discard those probes; require replacement master in pinned Liberty and reject missing-cell/black-box logs before accepting local results. Physical sizing helpers require non-NULL replacement and matching pins | Accepted dropped-event probes have known masters and reproduce CI baseline; missing-master guard tests pass |

| 81 | 2026-10-08 | Independent replay of extracted artifact constraints | Local replay appears positive (+1.393760ns) while actual diagnostic reports slow−0.603908ns | Artifact final/sdc is inherited PnR SDC with setup-to-latch masking; STAPostPNR used explicit fully timed signoff file. Reusing the inherited view repeats BUG63 | Mandatory exact-baseline comparison on37815131590 rejected all mismatched probes | Discard masked probes; use fully timed constraints, reproduce six CI values within1e-6ns, and preserve effective signoff SDC plus SHA256 in future extraction artifacts; helper passes that exact copy to STA | Constraint-preservation regression passes; actual diagnostic measurements were already correct |

| 82 | 2026-10-08 | Native stock route qualification | Run37858532319 refuses DRT despite passing fresh setup/hold | Stock antenna cleanup precedes timing repair; later timing/GRT changes leave15 antenna nets/17pins. Native screen did not check antennas after that repair | Fresh independent antenna gate in37858532319 | Conditional stock antenna repair with GRT_ALLOW_CONGESTION=false, verify resolved policy and actual repair command, preserve repaired guides (no full reroute; BUG79), then fresh CheckAntennas and all-corner STA/50ps hold. Tests reject remaining violations, congestion-allowed cleanup and negative timing |51 related checks pass; corrected physical run pending |

| 83 | 2026-10-09 | CI ECO connectivity audit | Multiline SRAM bus ports absent from logical cell comparison | Inner pin regex lacked DOTALL although outer instance regex accepted multiline text; vector connections wrapped across lines were silently skipped | Native hold100 sizing preparation on actual extracted netlist | DOTALL pin parsing; regression changes multiline SRAM A_ADDR wiring and requires refusal, actual six-cell prototype reaudited including SRAM buses | Local fix;70 focused checks pass |

| 84 | 2026-10-09 | Native routed GL/strength qualification | GL37895041603 and strength37895037616 refuse source before simulation/repair with configuration mismatch | DRT step config includes only step variables, omitting SYNTH_STRATEGY and hold-repair settings; validator and runner incorrectly treated it as full recipe. Synthetic fixtures included these omitted keys | Both actual CI source-validation failures | Validate clock/routing in step config and synthesis/hold target in saved full src/config_native_stock.json; runner uses audited full recipe. Regression omits synthesis from step config and rejects wrong full hold target; actual artifact validation passes |84 focused checks pass; physical reruns pending |

| 85 | 2026-10-09 | Native physical sizing targets | Strength37895412132 fails connectivity preflight before mutation | Target generation removed Verilog identifier escape but omitted bracket escapes preserved in actual OpenDB hierarchical net names; synthetic physical mocks used unescaped names | Actual OpenROAD target preflight; exported baseline matches all six logical targets; actual ODB serialized names and DEF confirm escaped brackets | Generate exact source ODB bracket escapes, preserve strict net equality and all-target preflight; real Tcl tests use observed escaped names. Error now identifies instance/pin/expected/actual |85 focused checks pass; corrected physical rerun pending |

| 86 | 2026-10-09 | Native ECO routing restart | DRT37945867391 fails DRT-0206, pins not visited on_19292_/_19312_; no extraction | Verified post-resize GRT DEF retains ordinary detailed routes from original routed source, including failing nets. New guides plus retained geometry leave a mixed routing restart after ECO/legalization; exact DRT failure lists driver pins24874/Y and24895/Y | Actual DRT connectivity failure and source/post-ECO DEF audit | Clear ordinary signal/clock dbWire geometry after legalization and before first fresh GRT, preserving POWER/GROUND and special wires/connectivity. Require positive reset receipt in screen/continuation; restart screen from original hold100, no GRT after antenna cleanup |81 focused tests pass; corrected screen37949660848 and DRT/extraction37954320974 succeed, final DRT0violations |

| 87 | 2026-10-09 | L3 servo test watchdog | A missing PWM edge could wait until workflow timeout; this is a test robustness gap, not a confirmed current-run hang | _servo_edge loops on output changes without a simulation-time bound | Review prompted by user concern at7/22; prior passing GL spent16min on servo test7 | Add25ms simulated timeout per edge versus20ms normal frame; targeted local RTL waveform assertions pass; captured waveform decoder checks pass outside sandbox. Remote GL37975960876 without this local guard passes22/22 | Local, no remote guarded run yet |

| 88 | 2026-10-09 | Local offline sigrok environment | Local servo waveform assertions pass but decoder returns empty output, causing duty-cycle assertion failure | Sandbox blocks libusb initialization before offline decoding; sigrok returns status0 with backend error on stderr. Decimal VCD timestamps were initially suspected but both original and integer-formatted capture decode correctly outside sandbox | Targeted L3 servo test and verbose sigrok log | Read-only captured-waveform decode outside sandbox yields7.5%/5.0%; no assertion skipped or decoder success inferred from exit status alone. Sparse VCD writer now emits whole integer ticks and rejects fractional clocks | Local environment diagnosis; no hardware bug |

| 89 | 2026-10-09 | Clock8 strength screen source validation | Run38011244004 stops before physical repair with Wrong extracted clock8 netlist | Helper reused DRT netlist SHA for separately exported final NL; bytes differ although all33779 cell identities/connections match | Source hash guard in38011244004 and local exact-view comparison | Pin exported SHA f4098dfd separately from DRT SHA15eba6e2, validate each at its own path, require logical equivalence; clarify workflow step names |103 focused tests pass and real exported-source target generation succeeds; physical rerun pending |

| 90 | 2026-10-10 | Hold route checkpoint validation | Run38102291599 fails before fresh STA/DRT with missing tt_um_tripwire.nl.def | Path.with_suffix replaced only final .v in compound .nl.v filename; mocked fixture repeated same path mistake | Real artifact checkpoint validation in38102291599 | Select actual sibling tt_um_tripwire.def explicitly; test fixture uses actual artifact naming and no nl.def file | Complete-chain tests pass against corrected naming; rerun pending |

| 91 | 2026-10-11 | Dominant partition saved-proposal validation | Deserialized partition proposals would be refused despite identical sink connectivity | JSON round-trip changes sink tuples into lists; direct Python equality treated this representation change as a changed plan | Review while preparing dominant screen continuation; new JSON round-trip regression | Compare canonical and saved proposals in JSON-normalized form; keep complete cell/net conservation checks unchanged | 116 focused checks pass; continuation not launched |

| 92 | 2026-10-11 | Clean SRAM bank screen launcher | Run38180541456 fails before synthesis: --force-run-dir directory does not exist | New launcher created screen root but not nested flow directory; pinned Docker CLI validates directory existence before flow execution | Actual failed CI command/parser diagnostic | Create a fresh empty flow directory before invoking CLI; refuse existing directories; regression checks directory at launch, stock image and no initial checkpoint | 99 focused tests pass; corrected physical rerun pending |

| 93 | 2026-10-11 | Clean SRAM post-timing antenna qualification | Run38181853373 reaches all-corner STA with setupWS0/fast hold83.3254ps but fails final gate:15antenna nets/17pins | Classic timing repair follows antenna repair and can introduce new antenna violations; clean-bank screen checked but omitted the conditional stock post-timing cleanup used in native_stock_route | Actual saved antenna metrics and strict qualification gate | Add conditional stock RepairAntennas→CheckAntennas, congestiondisallowed, unique log/state/view checks and antenna-only topology validation, then fresh STA/50psgate on repaired checkpoint; no full GRT after cleanup | 106focusedchecks pass including policy/rewire/missing-view/remaining-ant rejection; physicalrerun pending |

| 94 | 2026-10-11 | Stock antenna cleanup view provenance | Cleanup state updates ODB/DEF but inherits pre-cleanup NL/PNL, so comparing inherited NL to original cannot prove post-cleanup physical connectivity | Stock repair output formats omit refreshed netlists; logical comparison can compare same prior view twice | Audit of actual38184574265 state: ODB/DEF point to antenna cleanup, NL/PNL to flow43 timing repair | Preserve actual cleaned ODB as route source and require fresh DRT-exported NL to retain all original logic/connectivity with antenna-only additions before extraction; regression changes final exported wiring and requires refusal | 140focusedchecks pass; physicalcontinuation pending |

| 95 | 2026-10-12 | Electrical-screen qualification | Electrical screen38272508875 reports qualified despite 1 slew/16 fanout violations in every corner | Shared qualification checks timing/hold/antennas only; new electrical mode did not add an electrical acceptance gate | User review and actual all-corner checks reports | Electrical mode now requires explicit zero slew/fanout/cap counts in all three corners; missing counts/corners fail closed; retain separate timing/antenna and electrical qualification fields | 75 focused tests pass including nonzero/missing count/corner refusal; correction local, no rerun yet |

| 96 | 2026-10-12 | Parent repair-plan replay | Local canonical parent-plan comparison rejects identical physical plan | Summed area differs only at final floating-point representation bit across archived/current execution (464.4864 vs464.4863999999999) | Actual artifact/canonical replay before preparing residual launch | Normalize JSON tuples/lists and tolerate only summed area roundoff<=1e-9um2; all other geometry/connectivity fields exact | 101focused tests pass; regression accepts area roundoff but refuses actual area/wiring changes; actual27buffer conservation passes |

| 97 | 2026-10-12 | Electrical residual source-sink audit | Run38282937757 stops after eight-buffer insertion/GRT at Wrong or duplicated source sink | DEF names SRAM terminal A_ADDR[2], while Verilog maps nine-bit A_ADDR as concatenation; validator looked for nonexistent scalar pin | Actual failed traceback and baseline macro pins | Expand only known SRAM A_ADDR concatenation into nine explicit MSB-to-LSB bit connections; audit all original bits and refuse malformed widths/representations | 106focused tests pass; actual failed-run eight-buffer netlist conservation passes; regressions reject other-bit changes, wrong target, wrong width and unsupported representation |

| 98 | 2026-10-12 | Final DEF identifier normalization | Planning host_wdata[8] fanout encounters DEF net spelling with escaped brackets, incompatible with literal OpenDB/Tcl/Verilog identity | DEF escapes [ and ] while OpenDB and normalized Verilog use literal brackets | Actual finalDEF host_wdata[8] connectivity inspection | Normalize only DEF bracket escapes when mapping source nets and Tcl expectations; retain exact sourceDEF hash and reject unsafe Tcl tokens | 116focused tests pass including bracket normalization; actual-source Tcl plan parses and synthetic seven-buffer/one-resize conservation passes |

| 99 | 2026-10-12 | Electrical NOR4 sizing preflight | Run38286752555 stops before mutation because port_state[45] differs from OpenDB port_state[45\] spelling | DEF/Verilog and pinned OpenDB represent bracket escapes differently; reused sizing helper compares raw names | Actual Tcl preflight failure | Dedicated electrical helper resolves bracket-normalized name uniquely across physical nets, refuses missing/ambiguous aliases and compares connected net objects; resizing still preserves exact prior net objects | 117focused tests pass including runtime missing/ambiguous/escaped-name tests; no physical rerun result yet |

| 100 | 2026-10-12 | Cold incremental capacity restoration | No-edit38294805019 preserves all33909netroutes/NL/timing but reports zero demand | Pinned readSegments restores geometry without edge usage; startIncremental initializes/clears FastRoute resources. Geometry restoration alone cannot certify live capacity. readGuides seeds only3D usage, not full2D/3D state | Inspection of actual finalcongestion table and exact pinned GlobalRouter/FastRoute implementation | Do not mutate cold-restored router. New experiment performs one nativefullroute then buffers+antenna cleanup in sameprocess, requires positiveinitial/finaldemand andzerooverflow; audit only incrementalchanges after explicitrebase | 134focusedtests pass including zero-demand refusal, wrapperordering/freeze/source guards; actual repair not run yet |

| 101 | 2026-10-12 | Incremental placement freeze | Screen38301813030 stops before initial GRT with Unknown placement status | Helper confused DEF FIXED with OpenDB placement enum; pinned OpenROAD dcf36133 accepts LOCKED, not FIXED | Actual failed Tcl traceback; pinned dbTypes.h enum | Freeze existing PLACED/FIRM instances with LOCKED and restore original statuses; leave existing LOCKED/COVER instances unchanged | 31 focused tests pass; stricter Tcl mock rejects FIXED and verifies status restoration. Physical rerun pending |

| 102 | 2026-10-12 | Incremental antenna route audit | Run38302884774 completes routing but fails unexpected route changes before STA | Native antenna repair inserts six jumpers and three diodes; audit permitted only new-diode nets, omitting topology-preserving jumper repairs | Exact matched segment comparison: buffer phase changes only14planned nets; antenna phase changes9nets; log confirms6jumpers/3diodes, zerooverflow | Capture pinned check_antennas nonverbose violation report before repair; allow reported violating nets plus strictly validated new-diode nets, retain rejection of all unrelated routes | 32focused tests pass; report ordering, malformed/duplicate evidence and unrelated-route refusal covered. Physical rerun pending |

| 103 | 2026-10-12 | Extracted electrical report parser | Route38305592967 completes zeroDRC DRT/extraction then fails Incomplete electrical report | OpenSTA -violators omits section headings when corresponding violation count is zero; parser required every heading | Actual fast report lacks slew heading but prints slew count0; slow lacks capacitance heading but prints cap count0 | Permit omitted section only with exactly one explicit zero total; retain rejection of missing/nonzero/duplicate totals and row/count disagreement | 31focused tests pass; all3actual saved reports audit correctly and still reveal genuine electrical/timing failure |

| 104 | 2026-10-12 | Fixed-SPEF sizing STA contract | Run38314443440 stops in baseline with KeyError odb | Pinned STAPostPNR dereferences optional ODB after OpenSTA for unannotated-net filtering; helper removed it. Source review also found helper expected nonexistent OpenROAD metrics file from MultiCornerSTA | Actual failure traceback and pinned LibreLane openroad.py run_corner/run implementation | Retain originalODB solely for annotation filtering; timing uses hypotheticalNL+unchangedSPEF. Clear inputmetrics and read fresh aggregate state_out metrics with allcorner report checks; no physicalqualification claim | 35focusedtests pass including absentODB refusal, reference preservation, cleared stale metrics and real multicorner output layout; corrected physical-free diagnostic pending |

| 105 | 2026-10-12 | Combined repair power anchors | Offline prototype could choose SRAM as the new buffer power anchor | Macro terminals use VDD!/VSS!/VDDARRAY!, while identity helper requires standard-cell VDD/VSS | Prelaunch exact macroLEF and proposed anchor inspection | Choose source-connected standard-cell anchors only, refuse source with none; retain helper disconnected-power preflight | 53focusedtests pass including macro-only refusal; actual canonical76cell proposal contains no macro power anchors. No failed physical run |

| 106 | 2026-10-13 | Fanout repair/antenna ordering | Screens38349702735,38352108106 and38353731199 pass setup/hold but fail fanout on different nets after fixing the previous targets | Full reroute changes antenna exposure; native antenna repair adds new diode loads after the source-bound electrical partition, overloading previously legal data nets | Fresh all-corner electrical gate and saved NL/DEF diode inventory | Prepared bounded post-antenna BUF4 partitioning in the same initialized router process, with incremental reroute/native antenna repair, exact per-batch connectivity/diode audits, two-batch/64-buffer limit and unchanged final gates | 100 focused tests and actual-source synthetic conservation/audit pass; screen38356513586 converges in1batch/3buffers with all strict screen gates passing; extraction/official closure pending |

| 107 | 2026-10-13 | Qualified combined continuation proposal replay | Prelaunch independent replay rejects the same eight-buffer proposal from38356513586 | Summed footprint rounds to116.1216 locally versus116.12159999999997 in CI; continuation still compared total floats exactly | Independent actual-artifact canonical replay before DRT launch | Permit only finite summed area roundoff<=1e-9um2 in two area totals; all geometry, connectivity, counts and other fields remain exact | Actual canonical replay passes; regression rejects real area/coordinate/sink changes and NaN; no failed physical launch |

| 108 | 2026-10-13 | Extracted electrical gate completeness | Continuation could accept missing/empty extracted electrical summary if timing/antenna otherwise pass | all() over available rows did not require all measured corners; empty rows vacuously passed | Prelaunch code audit and new missing/empty-summary regressions | Require exact measured corner set and explicit true electrical-clean receipt in every row; retain all timing/antenna thresholds | Missing and empty summaries now fail after extraction; physical continuation pending |

| 109 | 2026-10-13 | Hierarchical clock load lookup | New clock-fanout inventory cannot find the reported driver in DEF attachment map | DEF escapes hierarchy brackets in instance names; STA reports canonical names. Earlier data-only targets did not exercise instance normalization | Prelaunch exact route inventory lookup for38433037592 clock driver | Review-bound canonical instance mode in plan/Tcl emission; reject canonical placement aliases; normalize actual pin identities and resolve OpenDB instance aliases uniquely | Actual nine-net/clock-diode proposal builds; escaped spelling/aliases/protected-leaf regressions pass; native screen38453218365 passes all strict gates and independently retains every functional clock/reset net |

| 110 | 2026-10-13 | Reusing post-antenna repairs across routed checkpoints | Screen38483400076 stops with Repeated or invalid post-antenna group before fresh timing | Helper restarts generated names at tripwire_postant_0_0 although its routed source already retains tripwire_postant_0_0/1/2 and their nets from an earlier pass | Actual job115591127920 exception and source38456657314 netlist inventory | Allocate monotonically increasing unused instance/net identities in each batch; preserve existing repair cells/nets and retain complete preflight, strict audit and two-batch/64-buffer limits | 57 focused tests pass, including inherited-instance and orphan-net collisions in both batches; screen38484835284 converges in1batch/3buffers and passes all strict gates |

| 111 | 2026-10-14 | Inherited manual repair prefix | Prelaunch plan for route38641675550 rejects Repeated combined repair | Proposed tripwire_fanout_finish_ names already exist from an older checkpoint | Actual-source combined_physical_plan.add collision guard before any physical execution | Include exact source-run ID in new manual buffer/net prefix; preserve inherited repairs and retain rejection guard | Corrected actual-source seven-buffer plan, all-cell/pin conservation and Tcl round-trip pass;57focused tests pass; screen38652802189 passes every strict gate and retains inherited repairs |

| 112 | 2026-10-14 | Extracted gate failure visibility | A final gate failure prints passing timing but omits electrical/antenna rows; evidence remains unavailable during a multi-gigabyte upload | Shared route helper raises a combined error without printing component reports; custom route uploads bulk evidence first | User-provided traceback for38668749394 and job upload status | Print exact timing/electrical/antenna reports on rejection; upload small gate summaries before bulk only when the current output has an extracted_gates receipt |42focused tests pass, covering rejected electrical/hold/antenna and incomplete-corner results, unchanged false qualification and fresh-receipt-first upload ordering; current run still uploading |

| 113 | 2026-10-15 | Paired diagnostic presentation | Independent replay of38762064184 differs in newly-failing row order while all measurements agree | Set iteration order depends on Python hash seed | Reparse of all six actual reports and paired-summary comparison | Sort matched net/check iteration and tie-break drift rows by net/check; no numeric/gate changes | Cross-hash-seed subprocess regression and paired measurement tests pass; original evidence agrees after canonical row sorting |

| 114 | 2026-10-15 | Conservative screen failure visibility | Early artifact38767625186 exposes only counts/maxima, requiring bulk reports to identify16margin-risk nets | New internal margin gate omitted offender identities in its receipt/error | Actual gate artifact11991610753 and independent full-report analysis | Store all offending net/pin/limit/actual/utilization rows by corner/check and print them on rejection; thresholds unchanged | Passing/failing gate regressions verify offender identities;103focused checks pass |

| 115 | 2026-10-15 | Dynamic SRAM data-input audit | Margin buffering of SRAM A_DIN bits is refused as an unknown sink | Validators expand nine A_ADDR bits but leave16-bit A_DIN concatenated; OpenDB receipts use individual data bits | Reproduction on actual mapped net11741→A_DIN[8] representation while investigating38773856018; exact failed-batch upload pending | Share strict address/data input bit expansion in both source-membership and full connectivity checks; preserve width/order and unrelated wiring rejection | Tests cover DIN bits0/8/15, wrong bit, unrelated mutation, malformed width; actual-source synthetic full conservation passes;97focused checks pass |

| 116 | 2026-10-15 | Native flow progress visibility | Run38823883005 has no persisted log advancement beyond Yosys SHARE, so stalled computation cannot be distinguished from log delivery | Workflow streams megabytes of verbose output without an independent heartbeat or synthesis-specific deadline; underlying stall cause remains unconfirmed | Active log blob Last-Modified and comparison with successful37990280838 | Watched replay stores full output as artifact, reduces Yosys verbosity, emits stage/container heartbeats and fails with retained evidence on bounded synthesis/total deadlines | Real child-process success/failure/timeout and stage-transition tests in test_ci_flow_watch.py; physical replay still required |
| 117 | 2026-10-15 | External pinned LibreLane synthesis configuration | Setting SYNTH_SHARE_RESOURCES=false would not bypass the observed SHARE pass | In3.1.0.dev3 the variable is declared but not consumed; synthesize.py calls share unconditionally | Inspection of the exact pinned wheel while preparing the stall workaround | Do not use that flag as a bypass; watched replay changes only YOSYS_LOG_LEVEL and preserves synthesis semantics | test_watched_recipe_changes_only_logging; no upstream fix or disabled-sharing claim |

| 118 | 2026-10-16 | Native clean-build repair effectiveness | Watched38827554368 receives55% margins yet retains electrical failures | Native post-GRT repair counts61slew/21capacitance problems but makes0resizes/0buffers; exact before/after NL identical. Effective wire limit0 is a hypothesis, not yet proven root cause | Actual repair log/config and independent33446-cell/hash comparison | Prepare one-setting native200µm wire-limit trial; retain all gates and inspect actual repair activity before adopting | test_wire_repair_trial_changes_only_positive_wire_limit; physical fix unproven |

| 119 | 2026-10-16 | Native screen gate evidence | Early receipt exposes electrical/reserve results but omits antenna counts, enabling an incomplete failure summary | evaluate uses antenna metrics in qualification but does not retain them in gates.json; workflow early upload omitted fresh antenna report | Independent fresh CheckAntennas download for38852051738 finds4nets/4pins despite electrical0 | Preserve antenna metrics in receipt and include fresh antenna metrics/reports in early artifact; acceptance gates unchanged | Existing clean/failing antenna gate tests now assert persisted antenna counts |

| 120 | 2026-10-16 | Native post-antenna timing reroute | Clean CTS100/wire100 screen38920116440 is antenna0/0 before final timing repair but2/2afterward | Native ordering runs antenna repair at10ratio margin before setup/hold repair and rerouting; the two failing nets keep identical terminals while physical antenna ratios change | Intermediate0/0check, final2/2report and actual terminal comparison fornet13678/net14679 | Prepare native antenna margin50trial, with all final guards unchanged; physical fix not yet proven | test_antenna_margin_changes_one_repair_target_and_preserves_constraints; explicit before/after antenna evidence retained in workflow |

| 121 | 2026-10-18 | Native antenna workflow preflight | Run39140902494 fails before synthesis with ImportError for Classic | Preflight imports Classic from librelane.flows, which does not re-export it in pinned3.1.0.dev3 | Actual workflow startup import | Import from librelane.flows.classic; execute the exact workflow Python against an isolated installation of the pinned wheel | test_workflow_preflight_with_installed_librelane; physical qualification still pending |

| 122 | 2026-10-18 | Clean native estimate-to-extracted timing gap | Screen39141162581 passes, but completed zero-DRC route39149073496 has slow setup−4.218642ns and fast hold42.531646ps<50ps | Estimated timing/electrical headroom does not establish extracted setup/hold; critical config-latch→dropped-counter path has49buffer outputs/10.790404ns buffer delay; exact estimation contribution not yet isolated | Strict extracted gates after DRT; original signoff SDC hash unchanged | Keep gates fixed; prepare wire150/hold125 native screen and read-only FF capture reports; no physical timing fix claimed | Existing extracted-gate rejection tests; test_native_wire150_screen covers bounded policy and read-only report selection |

| 123 | 2026-10-19 | External GitHub job step/log visibility | Successful docs39278561411 shows no steps; gh run view --log produces0bytes | Job API returns steps=[] despite a66589-byte direct job log proving execution; upstream telemetry inconsistency, exact cause unknown | Direct job118148580634/logs versus job metadata and CLI output | Retrieve raw job logs directly and inspect real command outcomes/artifacts before inferring no execution | Raw log /tmp/tripwire-docs-job-118148580634.log: docs check passed, PDF artifact12199131046 uploaded; no repo code fix required |

| 124 | 2026-10-19 | Native positive global setup target runtime | Setup4screen39304947404 stops before final gates after115minutes | Watchdog total6900s reached during ResizerTimingPostGRT(~4350s stage); CPU300–387%,~1.975GiB; last rows show0.0ns at config latch47655/D. Global positive setup effort on latches is implicated, not proven infinite loop | Watch receipt and raw job118239478381 log | Do not extend deadline/repeat unchanged; retain measured FF-capture guard but test native DELAY0mapping with global setup margin0 | test_native_delay0_screen proves one mapping change and actual pinned-schema/preflight support; no new physical improvement claim |

| 125 | 2026-10-19 | Isolated timing verifier firmware/test provenance | Expanded RTL replay reports WS2812 8.5µs inter-token gaps despite module equivalence | verify_timing_trial archives current tests/tools but frozen Sep30firmware; current WS2812test expects newer packed12-bit tokens while old firmware consumes8-bit bytes | Fresh expanded replay and exact program/test diff | Archive current programs with current tests/tools, retain frozen RTL/spec and regenerated resource tables; stop invalid mixed run and rerun matched suite | test_trial_matches_current_firmware_to_current_tests_on_frozen_rtl; preserved mismatched log /tmp/tripwire-native-resync-event-20261019/l3-mismatched-firmware.log |

| 126 | 2026-10-19 | SWD firmware WAIT/retry turnaround scheduling | After WAIT, the next request never starts; only WAIT reaches HOST_OUT | Turnaround loads between CLK2 and the second WAIT allow the two-clock burst to end before that WAIT is armed. Baseline trace ends after13rises with U1 WAIT active, OE released and retry routine blocked. Reproduced on event-late and resync/event RTL; model alone did not catch it | Expanded RTL replay and paired Icarus12 SWD diagnostics at period6 | Preload WAITF/CLK2/OE1 before emitting turnaround commands; same clock count, pin commands and protocol assertions, two fewer routine words, no RTL change | Four-period WAIT/retry with decoder passes Icarus12 and Verilator on frozen2/4 resync/event; 44model/assembler checks pass. Current-main four-period Icarus check also passes; corrected full Verilator replay22/22, no skips (results_l3_resync_fixed.xml) |

| 127 | 2026-10-20 | Read-only native stage diagnostic config paths | Run39476080033 fails before STA: SRAM GDS path resolves under runs/macro and is missing | Diagnostic JSON was moved from src into runs/native-stage-probe, changing LibreLane dir:: relative-path anchor | Read-only CI stage measurement, config loader error | test_native_stage_probe.py::test_main_preserves_relative_macro_paths_through_every_stage runs all five stage transitions, verifies macro resolution, immutable source databases and diagnostic-only receipt | tools commit in this publication group; CI rerun pending |

| 128 | 2026-10-20 | Post-hold repair policy preflight | Run39480456836 rejects the correct archived config before repair | Guard required serialized GRT_DESIGN_REPAIR_RUN_GRT=true, but pinned LibreLane3.1.0.dev3 defaults it true and the source input omits defaults; resolved source step config does enable rerouting | CI policy ValueError and local replay with actual archived source | test_native_posthold_repair_screen.py tests omitted/true/false/null/nonboolean settings and full runner with omitted default; actual archived config replay passes | tools fix in this publication group; physical rerun pending |

| 129 | 2026-10-20 | Native setup-reserve screen reporting | Electrical rejection hides measured setup reserve from gates.json | main calls enforce only after margin_screen returns successfully, so the first legitimate rejection short-circuits setup diagnostics | Failed cached screen39486256185; archived reports independently show slow capture2.918062ns | test_native_setup_reserve.py covers electrical rejection with passing/failing setup, stale true qualification and partial evidence; actual failed-run artifact replay preserves both failures | Reviewed fix approved for publication; physical qualification remains false |
| 130 | 2026-10-21 | Incremental control receipt metadata | Run39551558196 reports custom_image=false despite using the pinned instrumentation image | Generic native evaluator's default image metadata was inherited without annotation by the custom routing control | Review of successful diagnostic's gates.json against runner/image definition | test_native_incremental_route_control.py::test_custom_image_metadata_preserves_measured_rejection; archived receipt replay corrects image fields without changing measurements or qualification | Local fix prepared; no physical gate changed |

| 131 | 2026-10-21 | Selective physical-repair estimator ordering |39688233973 inserts/legalizes68buffers but aborts hold repair with EST-0104 inconsistent parasitics state before gate measurements | Custom hook seeded global-route parasitics before direct ODB edits and estimated again; incremental estimator state remained inconsistent at hold entry. Exact internal callback lifecycle is not independently reproduced locally | Actual OpenROAD log and saved selective.before/after netlists; full identity conservation passes | Move edits, legalization and edit reroute before the first parasitic estimate; retain a separate native incremental setup/hold interval and every acceptance gate | test_instrument_preserves_native_timing_after_audited_edits asserts one estimate after edits; Tcl ordering model passes corrected sequence and rejects early-estimate negative control. Actual pinned rerun still required |

| 132 | 2026-10-21 | Selective checkpoint timing-config location |39692139740 completes native repair/antenna but STA config validation cannot find SRAM GDS | Runner writes config under runs/wire600-selective-screen; inherited dir::../macro paths are relative to the config directory, and timing helper writes sibling configs there | Actual CLI path error before STAMidPNR; no final gate measurements | Write timing config alongside original bound src/config_native_stock.json so sibling corner configs retain the same macro base | test_timing_configs_preserve_relative_macro_base checks config identity, source-directory location and sibling macro resolution; pinned rerun pending |

| 133 | 2026-10-22 | Extracted sizing diagnostic replay | Incremental replace_cell scratch run reports setupWS0 while a fresh changed-netlist reload still reports−0.291047ns for the same eight strengths | Observed STA method discrepancy on converging latch paths; exact internal cause not isolated. No assertion of an OpenSTA engine bug | Independent fresh netlist/SPEF reload, preserving exact source constraints and checking baseline against CI | Use fresh netlist reload per case, enforce all-cell/pin conservation and baseline agreement; do not promote optimistic incremental results | wire600_fixed_spef.py reproduces baseline and selected11strength results at all3corners; diagnostic physical_qualified=false, actual physical screen still required |

| 134 | 2026-10-22 | Routed signoff diagnostic evidence |39883160399 fails strict raw Magic checks despite routeDRC0/LVS match; initial diagnostic did not classify known macro markers | Magic DRC checks different rules/views from detailed routing. All57924markers lie within SRAM and match historical baseline count;10overlaps are PDN stripes crossing abstract macro obstruction gap. This is consistent with documented macro-view limitations, not a proven waiver | Stock Magic DRC/overlap checkers and downloaded rectangle/feedback reports | Hash-bound wire600_mux_precheck classifies every rectangle/polygon, rejects outside or unexpected markers and preserves unchanged GDS for actual TT precheck. Raw failing diagnostic remains failed | Local actual-artifact packaging passes;19focused checks include outside/boundary markers, malformed rectangles and provenance rejection; independent precheck pending |

| 135 | 2026-10-23 | Compiler loader regression test | Promoted4-unit model writes all4units but test demands6 | Test hardcodes old resource count rather than checking every instantiated pin unit | Isolated promoted-spec model/compiler suite | Expected set now range(len(chip.pins)); loader/RTL unchanged |340tool tests pass on promoted2/4spec with independent sigrok decodes |
| 136 | 2026-10-23 | Full-design local/CI lint and synthesis scaffolding | Counter-era top checks omit SRAM blackbox/library clock gate and reject allowed latch stores; strict lint finds named optimized intermediates | Main scaffolding was not migrated with full-chip source list | Isolated check_all full candidate, Verilator and Yosys | Include macro blackbox and real library declarations, enforce latch-module whitelist, narrowly annotate bounded/dead/lean-only lint diagnostics; pin harness connects added ports when present | Full check_all passes,120pin tests and4top-level cases pass; unrelated lint warning remains fatal; no RTL logic changed |
| 137 | 2026-10-23 | L2 cursor injection anchor | Promoted late-cursor RTL baseline passes but driver finds0old q_inc mutation anchors | Verified TX rewrite moved normal increment to base_inc; fault driver recognized only old expression | Actual run_injections.py on proposed promotion | Explicitly recognize exactly one of two reviewed increment forms and mutate+1to+2; unknown/duplicate forms reject before credit | Targeted anchor tests pass; fresh real injection rerun records both baseline and detection evidence |
| 138 | 2026-10-23 | L2 variant compilation cache | A clean rerun exhibits priority-flip divergence99after prior mutation | Shared SIM_BUILD retained newer mutated Vtop when switching back to older source paths; make omitted rebuild | Real clean-baseline rerun and command log after earlier injection | Every baseline/mutation uses fresh private compile/results paths; no credit for simulator failure without scoreboard divergence | Isolated-build argument tests pass; fresh baseline/mutation rerun required; million-clock clean baseline independently passed before mutations |

| 139 | 2026-10-23 | Stock baseline screen container launch |39994480535 exits before synthesis with input device is not a TTY | New diagnostic omitted --docker-no-tty before LibreLane eager --dockerized option; Docker requested an interactive terminal on GitHub Actions | Failed CI container-launch log | Real pinned3.1.0.dev3 Click CLI test captures tty=False for fixed workflow command and tty=True for old control, with stock image unchanged; shell syntax passes | Workflow flag fixed; replacement run pending |

| 140 | 2026-10-23 | Stock post-CTS setup repair |39996448720 times out145minutes with2074endpoints unchanged through4054iterations | Confirmed stall is in setup repair with extra50ps target; sampled latch borrowing paths report0slack, making margin/latch interaction the leading hypothesis pending control | Direct GitHub job log and stage36fresh reports | Setting-only stock diagnostic PL_RESIZER_SETUP_SLACK_MARGIN=0; retain actual setup/hold checks and full acceptance gates | Prepared, not yet physically validated |

| 141 | 2026-10-23 | Stock global routing with clock NDR |40026122208 times out after setup/hold repair while rerunning50extra routing iterations per clock-net NDR removal | Stripped stock baseline defaults CTS_APPLY_NDR=half, re-exposing D-043clock-spacing congestion behavior;13GRT-0273warnings observed | Direct job log plus resolved CTS config and completed stage38STA | Matched diagnostic CTS_APPLY_NDR=none; normal PDK spacing/DRC and timing checks retained, no stock scripts modified | Schema/actual TT config/single-setting/source-identity/syntax audits pass; physical control pending |

| 142 | 2026-10-24 | Stock screen electrical qualification |40042584523job green but final typical report has5slew/1cap/180fanout errors and stage39has3738overflow | Job measured completion only; stock default clock clusters exceed observed fanout limit8on169clock rows, with11signal rows and SRAM load still unclosed | Fresh final checks.rpt/or_metrics plus GRT table; no inherited-corner credit | D-111clock8physical control and repeated read-only all-corner audit; no DRT qualification from green job | Exact counts recorded; control physically pending |

| 143 | 2026-10-24 | Stock full-corner qualification |40110884653completes and fixes clock fanout but fresh slow setup−1.31005ns,fast hold43.0439ps,50slow slew/1slow cap/14signal fanout errors remain | Native post-GRT electrical repair is disabled and SRAM output load exceeds limits; failing slow path originates at unit0cfg bit2. Contribution of each physical mechanism requires further measurement | Repeated read-only3corner audit,raw checks and hash-bound physical views | D-112native electrical repair/capacity control,all acceptance gates retained and no DRT on green measurement alone | D-112run40120999838clears all electrical counts; slow setup−0.447463ns/fast hold15.865psremain open under D-113 |

| 144 | 2026-10-24 | Final stock timing repair/reroute qualification |40127505533optimizer reaches0setup/125pshold but final all-corner slow setup−0.750799ns and antenna55nets/57pins; fast hold50.6384ps/electrical0 | Native final full GRT changes parasitics/antenna after repair; current netlist traces worst SRAM-read→dropped[28]path. No upstream bug claim | Independent fresh3corner+final antenna audit,not optimizer or inherited metrics | D-114proved late-select counter and earlier stock optimization candidate; preserve final read-only audits and all gates | Channel proofsN1..16,negative control,7channel+4RTLtests,local mapping/CI prep pass; physical result pending |

| 145 | 2026-10-25 | Local ideal-wire diagnostic export |Cached OpenSTA2.6rejects unused signed loop-wire declaration and newer report_checks option | Modern Yosys emits an unused signed loop-name wire; cached STA netlist parser/CLI is older than CI | Actual local mapped-netlist STA invocation | Purge unused wires before export and use supported default report grouping; same mapped Boolean cells retained, actual N5/N7STA completes | Local comparative diagnostics only; no RTL/stock-flow change or signoff credit |

| 146 | 2026-10-25 | Reusable mode-predicate proof driver | Standalone proofs pass but packaged helper cannot find trw_defs.vh | Quoting the Yosys -I option changes its option parsing; include path was not installed | Actual packaged helper replay | Run Yosys in its scratch directory with literal -Isrc and quoted source filenames; no hardware/tool change | Fresh helper replay passes all four induction/simulation cases and rejects wrong-mode mutant |

| 147 | 2026-10-26 | Stock final electrical qualification | Three branches pass pre-antenna buffering but final fanout is13/11/9 vs8 in40214888335 | Final DEF shows6/3/1antenna loads added to7/8/8original loads; exported netlists omit those physical cells | Fresh final all-corner checks plus final DEF and native antenna insertion log | D-117native jumper-only repair avoids diode-load growth, paired with earlier hold reserve; retain final antenna/electrical gates and stock order | Exact stock schema/config/source checks pass; physical validation pending |

| 148 | 2026-10-26 | Banked-staging proof replay adapter | Direct contract proofs pass but packaged replay cannot resolve gold_pin_cfg | Adapted runner omitted the new predecessor module from its Yosys read list | Actual end-to-end packaged replay | Read the source-bound predecessor alongside candidate and contract; retain semantic wrong-bank control | Corrected replay checks all four configuration variants; no hardware/tool change |

| 149 | 2026-10-26 | Diagnostic stock screen timeout |40427663913fails at145min immediately after physical antenna repair saves its checkpoint,before final audits | Our screen budget was not expanded for the100iteration/larger-hold recipe; no engine crash or fresh timing failure established | Direct GitHub step log/timestamps and complete48file checkpoint validation | Raise only diagnostic budgets190/30/240min and recover frozen-state read-only audits in a separate provenance/hash-guarded workflow |12validator tests plus actual GitHub/artifact48file and workflow syntax checks pass; recovery physical measurements pending |

| 150 | 2026-10-27 | Density control effectiveness | density54matches baseline timing/area/overflow and all5physical hashes exactly despite resolved density54 | GPL-0302automatically raises both54%and56%requests to minimum uniform61%; accepted config is not evidence of a changed physical solution | Actual GPL command/warning/effective density and physical hash comparison | Retire below-minimum density cases; check native command/step evidence and record effective density,explicitly reject clamped density-control requests |8effective-profile guard tests pass; actual density54log rejects and actual300umrepair command validates |

2026-10-27 follow-up to BUG144: native late75run40459607737passes timing/electrical but fresh antenna31nets/31pinsfails after full rerouting. Source-bound analysis finds all31net/pin pairs and sink types unchanged from before late repair; earlier repair used27jumpers/17diodes. Candidate native diode-only protection and a separate routing-reserve control retain stock ordering and all final gates. No claim of a tool bug or completed fix; physical validation pending.

Follow-up to BUG144 (2026-10-27): diode-only 40538578732 does not remove reroute antenna failures. All 45 diode instance/net connections survive, but 22 of 23 residual connections have no diode; the remaining protected net violates Metal2 while its detailed report shows a much larger allowed ratio only at Metal3. No claim that diodes disappeared or that every connected diode protects every processing layer. Stage43 already retains one violation. Derived source-bound evidence: spikes/phase2_stock_flow/late_diodes_residual_evidence.json. Native repair-margin and early-buffer-pressure controls are prepared; final fresh gates remain unchanged and the issue remains open.

Follow-up to BUG150 (2026-10-27): native antenna ratio_margin50 in40570929866 is confirmed in the executed command, yet all five final physical-view hashes and source state match the ratio_margin10reference40538578732 exactly. Command execution is necessary but insufficient evidence of physical effect. Guard against treating this control as increased coverage; root engine mechanism is not established. Do not combine/repeat it as an improvement without new evidence.

Follow-up to BUG144 (2026-10-27): lower early hold run40570933800 removes final global overflow but retains23antenna nets/24pins and two slow slew pins. Both slew pins are the same NOR4_1→BUF1 connection, not two independent failing nets. All24antenna connections predate late repair;23entries lack a diode. Source-bound derived evidence in early175_residual_evidence.json. D-127tests native long-wire/slew repair controls; no completed fix or upstream tool defect claimed.

Follow-up to BUG150 (2026-10-27): slew margin30run40602604357executes the selected native argument but final five physical-view hashes and source state equal reference40570933800exactly. Command validation alone does not establish physical improvement; retire this ineffective control. Internal engine reason remains unproven.

Follow-up to BUG144 (2026-10-27): wire20040602600864has seven existing antenna sink pairs (eight summary rows because net2838appears on two layers); six nets have no diode. Native late repair reports75psworst hold before later placement/rerouting, but final fast audit is−25.5704ps. Final worst slot-latch→register path has375.281psreported launch/capture clock difference; same-path drift remains unproven. D-128tests extra native late reserve independently of further wire shortening; no gate/uncertainty waiver or completed fix claimed.

| 151 | 2026-10-28 | Native late hold versus SRAM setup | Late hold175run40621704922passes fast hold but slow setup fails−0.583896ns | Five new dlygate4sd3 cells contribute3.353122nson final SRAM DOUT[11]→register setup path; full path/clock/routing interaction remains,not a sole-cause claim | Fresh slow max report plus exact pre/post-late netlist identities | D-129tests native clock-level balance or excluding the coarsest delay cell separately; all existing final gates now enforced in diagnostic job | Fifty guard/gate tests and exact prep/schema/TTmerge/syntax pass; physical fixes unproven |

The stock diagnostic's earlier success status explicitly meant measurement completion. It now has a separate strict final qualification step so green requires all screen gates together. This changes diagnostic reporting, not official GDS jobs or acceptance limits. Measurement artifacts remain uploaded even on gate failure. Source-bound root evidence is spikes/phase2_stock_flow/coupled_timing_root_cause.json.

Follow-up to BUG151 (2026-10-28): both targeted root controls fail final qualification. Clock balance40642215343executes its flag but final five physical-view hashes equal reference (source stateJSONdiffers). Global coarse-cell exclusion40642218333is effective (zero excluded cells) yet worsens fast hold, slew and congestion. Thus the earlier five-cell contribution is real but does not prove global exclusion is the fix. Gate failures are actual design thresholds; no workflow/tool error or gate relaxation justified.

| 152 | 2026-10-28 | Local offline protocol decoder | Several protocol tests get empty sigrok output despite valid independent-model frames | Sandbox blocks libusb initialization even for VCD input; CLI returns0with stderr error and no annotations | Existing expected-decoded-packet assertions and direct same-file decoder replay | Run offline VCD decode with host permissions; same WS2812file emits expected colors; do not disable decoder assertions | Full matched-source protocol suite rerun in progress; no hardware change for this environment fix |

Follow-up to BUG151: D-130rewrites equivalent lane arbitration so late SRAM eligibility selects between precomputed reflex winners instead of preceding the priority encoder and slot reduction. Whole-lane2157point equivalence and mutant-sensitive winner contract pass. Physical timing is not yet proved. Initial full-chip mixed-table invocation was corrected by using the complete candidate checkout; no source change was needed for that invocation error. The local checker also uses a direct SAT output property to avoid the newer Yosys $check-cell/backend mismatch; both positive and negative properties now execute successfully.

Follow-up to BUG151 (2026-10-28): full-width lane preselection40723256006fails final qualification despite its proof and functional regressions. Worst setup moves to U0IDLEbit7configuration; no SRAM startpoint appears in1000reported worst paths,but that doesnot quantify its slack. Area/routing regress (+9529.23um²and311overflowvs5inreference). D-131shares the wide data reduction,retaining only dual priority masks; proof and local mapping verify a much smaller206.766um²/lane overhead. Physical closure remains unproved.

Follow-up to BUG144 (2026-10-28): shared-priority40762963258has six residual antenna nets,including one clock leaf spanning419.82umbycellorigins. The outlier and reviewed other latch/hold-FFpositions match fromCTSthroughfinalrepair; do not attribute this separation to late cell movement. Native root-wire repair doesnot target thisleaf. D-132tests sink-cluster diameter while preserving all gates; actual final geometry/timing remains unproved.


2026-10-28 follow-up to the residual timing/antenna failure (BUG144): run 40762963258 reaches native zero antenna violations and the internal 175 ps hold target before final legalization/rerouting. Final independent results regress to 3.2 ps fast hold and six antennas. All six residual nets have reoriented common instances even where cell origins are unchanged; only one changes its connection set. Root cause is localized to the later physical operations, with the specific contribution of mirroring versus rerouting still unproved. The existing final strict gate catches the regression; new native mirroring guards reject an ineffective fallback control. No acceptance waiver or claim of a fixed design.


2026-11-02 follow-up to BUG144: clock100's remaining configuration-address branch motivates D-136coarse write-address predecode. Host/SPI comparisons and full/lean phase contracts pass; deliberate wrong selectors are detected. The first draft proof harness omitted its explicit selector wire and failed,as intended for an undriven selector; the corrected source-bound harness and negative controls now pass/reject appropriately. This was a local verification draft issue,not evidence of a shipped RTL bug. The source/patch hashes prevent applying the prototype to a different checkpoint. Physical antenna closure is still unproved; no rule or timing gate is waived.


2026-11-03 follow-up to BUG144: source investigation for D-138 finds OpenROAD26Q2 applies ratio_margin to PAR/PSR but not CAR/CSR. All five clock100 residuals fail cumulative-area rules,so an increased margin alone is not a direct remedy. Dependency-source attribution and checker hash are recorded in minimum_buffer_evidence.json; no upstream tool/checker patch or relaxed gate. Four failing inputs are the smallest buffers; a native minimum-buffer policy is prepared with a final absence guard and consistent explicit buffer setting. Physical fix remains unproved.


2026-11-03 follow-up to BUG144/D-139: no-mirroring41584011383 executes as intended but regresses to11antennas,7slow slew and35overflow while timing passes. Retire this global control on the minimum-buffer recipe. Endpoint orientation changes were an observation,not proof of the exclusive cause or a sufficient fix. The final strict gate correctly rejects it; no gate/tool change is justified. Raw repeated evidence is minbuf2_no_mirror_result.json.


2026-11-03 protected-endpoint feasibility launcher bug:41675925791fails both cases before flow startup because the native CLI requires --force-run-dir to name an existing directory. The new workflow omitted mkdir,unlike the established screen launcher. Fixed own workflow to create the fresh run directory first. Exact shell-block rehearsal with a CLI shim verifies the directory exists at invocation and propagates a deliberate nonzero status. No endpoint/physical result or gate change follows from this launcher failure.


2026-11-03 controlled antenna-efficacy protection scope:41687882723fails both cases in native post-GRTdesign repair with RSZ-3006. Freezing trw_ap_driveralso freezes its input pin,so the long external ui_in[1]wire cannot receive a required buffer. This is an overconstrained probe,not a diode-efficacy result or an upstream tool bug. Narrow protection to shared node/sink/diode and leave upstream driver repairable. Checker optionally accepts equivalent buffer drive sizing while still enforcing sink/diode common-node connectivity;default earlier-probe behavior remains strict.188checks and both exact TT merges pass;native correction pending.

2026-11-03 local sigrok sandbox initialization: host-word prototype replay reaches an empty UART decoder response although the protocol-model assertions pass. sigrok-cli inside the sandbox prints libusb_init LIBUSB_ERROR_OTHER and exits0without normal output,even with --version. The same saved simulation VCD outside the sandbox decodes54a5at9600baud,matching the last UART testcase. Root cause is local sandbox/library initialization,not an established RTL defect. Caught by existing L3UART external decoder assertion. Full22caseRTL model replay passes with optional sigrok skipped;independent outside-sandbox decode covers only the saved finalUART trace. Future local decoder-enabled runs need an environment where sigrok initializes;no test assertion,CIgate or hardware change was made to hide this failure.

2026-11-03 guarded-word protection log audit:41752009661protected case completes native physical flow and preserves all seven gates/four mask nodes,but the new audit rejects all repair-stage logs. Raw native logs print hierarchical array indices as \[0\],while final Verilog and checker names use [0]. Literal substring matching therefore misses eight correctly protected objects in every required stage. Fixed only log parsing:read actual typed native Net/Instance protection messages and normalize bracket escapes;all objects/stages and direct connection checks remain mandatory. Tests cover escaped/plain names,missing objects,wrong object kinds and unrelated notes.214focused checks pass;corrected read-only replay of both actual artifacts passes,the disabled control still reports six gates detached. No hardware,physical config or full-design gate change. Clean native retry pending.

### 2026-11-04 — Native mirroring audit expected an unlogged command

Symptom: both antenna-mode replay jobs41915437265failed after completed physical measurements with “Late mirroring missing”. Root cause: native dpl.tcl invokes optimize_mirroring without log_cmd, so the expected echoed command is absent. Actual DPL-0020 completion messages confirm20500instances mirrored. Caught by replay audit. Fix requires the anchored native completion message, including valid zero count; test_native_mirroring_audit.py rejects absent completion, comment text and command-only logs. Five regression checks pass. Original failed CI is not reclassified; recovered measurements remain diagnostic.

### 2026-11-05 — Targeted sizing preflight used Verilog rather than OpenDB bus spelling

41966771228edited arm stopped before mutation at _38673_/B: expected u_chip.g_lane[1].slots[626], native getName returns escaped closing brackets. Correct exact expected Tcl literal to native spelling; no normalization or gate relaxation. Actual Tcl target-list evaluation now retains native escapes; seven helper preflight/mutation regressions pass via Yosys Tcl. Control arm completed. Retry edited arm only; no physical repair result claimed from original failed arm.

Follow-up41968668727: first spelling correction was incomplete because wrapped logs hid backslashes before opening brackets. Raw artifact log shows OpenDB escapes both opening and closing brackets. Correct all four, retain exact identity comparison, and add test_targeted_antenna_native_name.py evaluating the actual Tcl target list against raw captured spelling in hex. One new regression plus seven existing helper checks pass. Both failed edited runs stopped during preflight before mutation.

### 2026-11-05 — Targeted diode audit read an inherited netlist

41969199853completes sizing/legalization/diode/rerouting, then added-cell assertion fails because native insertion/GRT states inherit pre-diode NL while updated ODB/DEFcontainsdiode. Fix exports fresh NL fromfinalODBbeforeconnectivityaudit. Recover hash-bound existing physical outputs; resume regression verifies first operation is read-only export, not repeated edits/routing. Original failed CI remainsfailed and no timingclosureclaim.

### 2026-11-05 — OpenROAD embedded Python lacks host LibreLane package

Calibration41975191740fails before design load: embedded Python importlibrelane raisesModuleNotFoundError, although container python3hasthatpackage. Remove package import/OdbReaderdependency; use native openroadTech/Design and the same routing-setup calls from pinned helper. No sys.path injection of incompatible external packages. Scriptcompile/actionlint and17routeaudit regressionspass; native runtime stillpending. No route-preservation result from failedjob.

### 2026-11-05 — Native master swap crashes without loaded Liberty

41978310217editedarmSIGSEGVinside sta::equivCellPorts/dbStaCbk::inDbInstSwapMasterBefore during dbInst::swapMaster;noeditcontrolpasses. Geometric database had no timinglibraries loaded (GRT-0300warning), so swap callback lacks cell data. Load exact resolved default-corner standard/I/O/macroLibertybeforeDBread and verify each original/replacementlibrarycell exists beforeedits. Newselectiontestsrejectmissing/ambiguous/unresolvedmodels. Nativecorrectedruntimepending;no newphysicalresultclaimed.


2026-11-05 C-selector geometry audit net lookup: run42110354960 restores all43 bound files and exports geometry/readback, then fails at logical `u_chip.g_lane[1].ot[26]`. Root cause: the new diagnostic assumed Verilog's logical bracket spelling was identical to OpenDB's escaped name. Fix the diagnostic to resolve a unique exact logical/escaped spelling, pass the database's actual name to the antenna checker, and reject ambiguity. Regressions execute Tcl for logical and escaped names plus missing clock, ambiguous spelling and ambiguous driver cases.29 probe/checkpoint tests pass; native rerun pending. No physical/timing fix or acceptance change is claimed.


2026-11-05 C-selector local repair placement/error propagation: run42119036887's unchanged control passes. Edited arm reports antenna0/timing/electrical pass but overflow17. Deeper native log inspection finds STA-0564 because our `detailed_placement -max_displacement 20 20` supplied an extra positional argument; check_placement then reports three overlaps/DPL-0033. OpenROAD's Python evalTclString did not raise, so execution wrongly continued. The edited result is invalid. Exact binary commitdcf36133 Opendp.tcl documents one scalar or one list argument. Correct to `-max_displacement {20 20}`, require explicit Tcl catch/success markers for placement/check/export, require pre/post-router placement-check receipts, and reject native ERROR log entries. Regressions execute Tcl with the malformed argument list and deliberately failed placement check;71 related tests pass. Rerun from the original frozen source; do not reuse the illegal edited checkpoint or relax overflow.


2026-11-05 added antenna-cell supply connectivity: inspection of42122049674's actual DEF finds the new diodes only on signal nets, while pinned LEF includes VDD/VSS pins. This was a gap in our diagnostic cell insertion; the earlier results remain limited to placement/timing/antenna/congestion and never qualified LVS/precheck. Connect each added diode's VDD/VSS to its anchor's existing supply nets and assert those connections after routing. Add wrong/missing-supply regression. No original-cell supply connection changes. Native execution pending.


2026-11-06 local selector-prototype test setup: invoking the main test directory against isolated2lane/4unit source used the main generated3lane/6unit software fabric map. Host forwarding read0x4000/no data; unchanged-source control reproduced the same failure, so this was not evidence of a selector regression. Root cause: testROOT imported the wrong generated tripwire_spec.py, assigning wrong consumer indices. Rerun from the prepared2/4 test directory and assert generated software unit/consumer counts match TRW_UNITS/TRW_NCONS before simulation (4/9). All five matched prototype smoke tests pass. Keep the isolated test source and generated software paired; never promote mismatched-harness failures or passes as functional evidence.


2026-11-06 offline sigrok under the filesystem sandbox: full RTL protocol assertions first pass their independent Python waveform checks, then UART/MIDI offline decode assertions see empty stdout. Root cause: even offline sigrok-cli initializes libusb; the sandbox reports LIBUSB_ERROR_OTHER and this installed CLI exits without decoder output. `sigrok-cli --version` in the same environment exposes the failure. Outside the sandbox the real0.7.2/libsigrokdecode0.5.3 CLI responds normally. Stop only the affected sandboxed simulation and rerun all22 cases with TRIPWIRE_SKIP_SIGROK=0 and a successful version preflight outside the sandbox. UART TX/RX, MIDI and subsequent cases now pass; do not count the earlier environment failures as RTL failures or silently skip decoder checks.


2026-11-07 prelaunch residual-reroute trigger: draft residual repair marked two data nets dirty but did not move/change any of their pins. Exact pinned GlobalRouter::updateDirtyNets checks pinPositionsChanged before rerouting, so addDirtyNet alone would leave the congestion routes intact. Caught by exact engine-source review before any run was dispatched. Add one passive diode at a source-bound free site on each of net12232/net13408, causing genuine pin-multiset changes while preserving original cells/connections. New plan regression requires these two diode/net bindings; native preflight verifies actual segment crossings, full inventory/supply/placement audit and strict final gates still apply. Eight total passive cells,43.5456um2; native effectiveness unproved until screen result.


2026-11-07 residual diode orientation API: edited arm42351292687 fails before routing at dbInst.setOrient with ValueError: Unknown orientation. Offline row planning serialized DEF N/FS spellings; pinned OpenDB Python expects R0/MX (FN→MY,S→R180). Unchanged arm restored the same source and passed routing/connectivity, isolating this to edit plan/API conversion. Correct all eight serialized orientations without changing sites, footprints, nets or gates. Add a pre-edit native-orientation allowlist and tests rejecting DEF aliases, accepting canonical native values, and comparing the plan back to DEF-derived source-row orientation. Discard the incomplete edited arm; start from the original combined checkpoint. No edited timing/antenna/congestion result exists from this failure.


2026-11-07 residual native maze failure: corrected42352026821 passes orientation and native placement, then pinned OpenROADdcf36133 aborts GRT-0183 on net15518 while rerouting8nets. Unchanged control succeeds. Underlying engine/attachment cause unproved; no claim of a corrected physical repair or new timing result. Preserve exact source, plan, before.segments and native log for isolation. Existing strict workflow fails on native exception and skips downstream qualification, preventing invalid closure evidence.


2026-11-07 local-route compare receipt labels: green42394957445's generic geometry_result lists the seven authorized changed nets as "unexpected" and unchanged_routes_preserved=false because compare() was called without its allowed set. The native adapter separately proved complete loaded geometry equals the frozen explicit edit ledger, and all physical gates passed; this metadata is not the scope proof. Correct future calls to supply the reviewed changed-net set. Before DRT, independently re-audit the complete45192-net before/after atomic maps against the frozen original and ledger hashes, and retain the historical file unchanged. New restoration tests cover scope tampering; do not accept a boolean override without the full graph audit.


2026-11-07 detailed-route timeout evidence loss: run42401125214 reaches330-minute step timeout during expensive iteration43, with39 markers in partial progress after96 at the end of42. DRT_SAVE_DRC_REPORT_ITERS=None and DRT_SAVE_SNAPSHOTS=False leave no spatial DRC report/completed routed checkpoint in artifact13596501431. Root cause of the remaining physical violations is not yet established. Prepare report-every-iteration capture in our full continuation and a separate42-iteration diagnostic that never qualifies signoff. Four diagnostic-control tests cover the fixed20ns source, limited config changes and original-config immutability; native diagnostic execution remains pending.


2026-11-08 whole-chip Icarus13 synthesis-path test setup: compiling both the enable-drive candidate and byte-identical unmodified combined reference fails before simulation at existing forward declarations: chip hin_free, TXa_idle and configuration wdata_even/odd referenced before declaration. Icarus13 explicitly reports declaration-after-use; normal systemIcarus12RTL and Yosys/Verilator paths already pass. This is not a buffer-candidate failure and no whole-chip foundry-cell pass is claimed. The actualSYNTHESISslot module compiles and passes with realIHPcells/Icarus13; normalmatchedchip smokes pass separately. Keep declaration compatibility as a reviewed integration cleanup, verify original/candidate control and finalmapped-netlistGL, and do not silently reorder three unrelatedsourcefiles within this one-hardware-change trial. Rawcontrol log /tmp/slot-drive-baseline-iverilog13.log.

2026-11-08 local full-suite invocation: passing COMPILE_ARGS on make's command line suppressed cocotb's appended Verilator --prefixVtop/VPI options; compilation emitted Vtb_chip files then make couldnotfind Vtop.mk. Correct the local runner to use its Makefile defaults instead of overriding COMPILE_ARGS; no RTL/tool/acceptance change. Realdecoder preflight and actual test execution must complete before any full-suite claim. This local harness failure is not physicalscreen evidence.

2026-11-09 updated-stock compatibility harness: both arms of42653943190 pass source/config generation and engine identity capture but stop in CLI parsing before synthesis: --force-run-dir requires an existing directory. New diagnostic omitted mkdir used by our established screens and by official Project.harden(). Add mkdir -p runs/official-nov9-preflight before invocation. Root cause is diagnostic setup, not geometry/timing/SRAM. Local extracted-shell setup check covers directory creation before the exact native command; rerun required for actual compatibility evidence. No hardware, tool override, gate or official-job change.

2026-11-09 hold125 screen harness: first launch of gds-official-dev4-hold125-screen fails before synthesis because the compatibility geometry preflight hardcodes only the original clock75 project-config digest; the new reviewed hold125 variant is rejected. The copied screen also accidentally retained its 6x4/8x4 matrix. Fix the preflight to accept only both explicit reviewed hashes and bind the observed hash into its receipt; constrain the targeted rerun to8x4. Screen acceptance limits unchanged. No native physical result from the failed setup attempt.

| 153 | 2026-11-09 | Exact dev4 screen-to-route continuation | Run 42711004276 fails in pre-route source requalification before DRT with `NameError: root is not defined` | Refactor removed a local `root` binding but left `inventory(root)` in the provenance check | Failed `Requalify the exact checkpoint before routing` step log; no DRT ran | Pass `Path('.')` to the source inventory and cover acceptance plus mismatched-inventory rejection with `test_official_dev4_route.py` | Fixed in 4267909; focused regression checks pass; follow-up run exposed the separate missing-receipt assumption below |
| 154 | 2026-11-09 | Exact dev4 screen artifact compatibility binding | Run 42711941485 stops before DRT with `FileNotFoundError: compatibility-native.json` | The route helper expected a receipt emitted by the separate Nov 9 preflight; this screen artifact records engine identity as `compatibility-engine.json` and its completed physical checkpoint/gate receipt | Failed `Requalify the exact checkpoint before routing` step log; no DRT ran | Bind to `compatibility-engine.json` plus the actual screened checkpoint, and fixture-test the screen artifact’s real receipt shape | Fix prepared; focused regression checks and rerun pending |
| 155 | 2026-11-09 | Exact dev4 detailed-route runner environment | Run 42712707249 passes source restoration, stock engine identity, and checkpoint requalification, then stops before OpenROAD starts with `KeyError: 'PDK_ROOT'` | `prepare` initializes `PDK_ROOT` only in its Python process; the later route step is a new process, and neither job exported the runner’s `/home/runner/pdk` path | `Run stock detailed routing only` traceback; route engine was never invoked | Export `PDK_ROOT: /home/runner/pdk` in both route and extraction jobs, and test both workflow job environments | Fixed in 953d9f6; run 42714224766 passed this guard and exposed the separate resolved-root issue below |
| 156 | 2026-11-09 | Exact dev4 route PDK resolution | Run 42714224766 passes checkpoint qualification but LibreLane exits before DRT with `The PDK ihp-sg13cmos5l was not found` | `/home/runner/pdk` is the Ciel cache root; `prepare` resolves the actual PDK beneath its pinned revision directory and sets that exact path only in its own process. The route process received the cache root, not the resolved revision root | DRT step log from 42714224766; no OpenROAD routing step ran | Persist the validated `resolved.json` PDK root in the pre-route gate receipt, restore it in the route process, and reject any path not named for the pinned PDK revision with the expected PDK directory | Fixed in ef283e6; focused tests passed 5/5; retry 42716036741 completed DRT and extraction |

### 2026-11-12 — C-pad prototype fails strict width lint (open)

Symptom: Verilator 5.053 with `--lint-only -Wall scripts/ci/promoted_rtl.vlt` rejects both native-drive reference 43178099947 and the TX cursor candidate at `trw_pin_io.v:48` with WIDTHEXPAND. Root cause: the five-bit `pin_c` is compared with the 32-bit integer loop index `c_pi`. Caught during the TX cursor experiment's whole-chip lint; logs are local at `/tmp/tripwire-tx-specsub/lint.log` and `lint-reference.log`. Filtering only WIDTHEXPAND makes candidate lint pass, but is diagnostic evidence, not a fix or a clean strict-lint claim. No suppression or unrelated IO source change is added to the screen. Before promotion, explicitly size the selector comparison, prove its equivalence across all selector values/pad inputs, and run unfiltered whole-chip lint on the exact integrated source. Follow-up: isolated width cleanup `spikes/phase2_stock_flow/c_pad_width/c_pad_width.patch` uses `c_pi[4:0]`. All53 module equivalence points pass; a4-bit index mutant fails. Unfiltered whole-chip strict lint passes on the prepared native-drive source with this sole cleanup. Main source/historical patches and active screen remain unchanged; integration is pending.


### 2026-11-12 — Four-bank prototype changed the cached carrier predicate (isolated trial)

Symptom: the first four-bank configuration staging prototype fails the carrier-active proof; targeted zero/sparse-bit phase stimulation reproduces the mismatch at cycle13. Root cause: replacing parity stages used by the live cached carrier predicate with bank-specific stages changes the values available to that predicate during high-phase bus motion. Caught by full-output configuration phase equivalence; the ordinary2080-cycle randomized phase test had passed. The revised scratch prototype retains the original carrier-predicate staging and changes only word-data branches. It passes all429/561 phase proof points for FULL=0/1, the targeted carrier test and both133152-cycle exhaustive phase simulations. The trial is nevertheless rejected because mapped timing/area regress; none of this prototype is integrated. Regression evidence remains in /tmp/tripwire-cfg-four-banks/carrier.log and carrier_fixed.log.

### 2026-11-16 — L2 priority mutation runner did not recognize shared-priority RTL
- Symptom: refreshed exact-candidate L2-INJECT stops after its clean RX baseline with zero mutation-anchor matches; no mutation pass is claimed.
- Root cause: the runner recognized only `onehot = cand & (~cand + 1)`, while the reviewed optimized lane computes `first_ready` and `first_urgent` separately.
- Fix: accept exactly one of the two reviewed forms and reverse ordinary-ready priority in the optimized form; reject absent, duplicated or ambiguous anchors. Preserve isolated compilation, clean baselines and mandatory scoreboard-divergence checks.
- Checks: `scripts/ci/test_promoted_checks.py` covers both forms and unknown/duplicate rejection. Fresh full mutation run remains pending until actual priority/cursor divergences are observed.

### 2026-11-16 — Extracted diagnostic used legacy hold uncertainty rather than stock fallback
- Symptom: diagnostic43629225955 fast hold+0.301340ns is measured with0.10ns hold uncertainty, while the stock native flow uses0.25ns. It must not be presented as stock-constrained extracted evidence.
- Root cause: extracted_timing.py explicitly copies src/signoff.sdc, which sources native base.sdc then overrides hold uncertainty to0.10ns. Candidate config itself has no custom SIGNOFF_SDC_FILE or PNR_SDC_FILE, so the stock screen does not select that file.
- Prepared fix: explicit --stock-constraints extraction mode uses native base.sdc without the legacy override; rejects custom PnR constraints/nonstock uncertainty and validates fresh max/min report uncertainty at every corner. Existing historical diagnostic mode remains available and is not relabeled.
- Checks: test_extracted_timing.py covers stock wrapper, invalid config and report rejection; actual legacy min report is rejected and actual native0.25ns report accepted. Fresh stock-constrained extracted replay remains pending. Setup uncertainty is unchanged; do not infer a measured stock hold result by subtraction.

### 2026-11-16 — Optional output-cache proof omitted parameter elaboration
- Symptom: the first TX-cache proof passed even when a stale-IDLE negative control was introduced; that pass is invalidated.
- Root cause: flattening without an earlier hierarchy/elaboration pass did not activate the parameterized cache branch. Correct proof must derive USE_LEVEL_CACHE=1 before flattening.
- Fix: reproduce hierarchy -check before processing/flattening. Valid TX output proofs pass FULL0/1 with one private optimized combinational nlvx correspondence excluded (all outputs/state retained); stale-IDLE mutants fail at lvl. BS proofs pass both SAMPLE_DELTA variants with no blacklist; mutants fail. Independent valid bounded TX miters timed out and are not claimed as passes.
- Check: spikes/phase2_stock_flow/level_cache/verify.py reproduces both valid cases and required output-fault rejection for both engines. Five top-port two-phase comparisons also pass on the composed actual chip, including live IDLE writes. No whole-chip formal or physical closure claimed.

### 2026-11-16 — New reviewed gate config missing from tile-preflight allowlist
- Symptom: screen43971723310 passes cache/exclusion preparation then stops at Select only the comparison tile size, before tool installation or synthesis.
- Root cause: the exact config hash was recorded in the candidate receipt but omitted from official_nov9_preflight.CONFIGS. Initial local checks stopped before that downstream preflight.
- Fix: admit only reviewed155c0c8efe5375f12cd34feb5d4a559c860d2f94970be7d2bf150fbb50b6e9af; preserve all existing geometry/source/clock/macro/config checks. No constraint or gate change.
- Check: test_cache_gate_profile.py now ties the reviewed candidate hash to the tile allowlist; actual frozen-source→one-setting prepare→8x4 preflight passes. Full official input generation checked separately before relaunch.

### 2026-11-16 — Extra post-antenna full reroute recreates antenna failures
- Symptom: configured screen43994989722late antenna repair reaches0but final fresh check reports3nets/pins; timing/electrical/overflowpass.
- Root cause: added full GlobalRouting-1changes geometry after antenna repair; oldcleanreport no longer describes finalDB. Added reroute was intended to obtain numeric finaloverflowevidence, not a required original Classicstep.
- Prepared correction: new clean D182config leaves antenna repairlast; retain exactnativecongestion rejection, zero precedingfull-routeoverflow and every freshfinalgate. Explicitly report verification method; do not relabel failed43994989722or skip an originalstep.
- Checks: test_cache_post_antenna.py covers actualcheckpointchain, no laterroute, noallowcongestion, full originalgate preservation, fresh netlistconservation/repeatability and strictsetup. Physicalcorrectionpending; no passclaim.

### 2026-11-17 — Routed protocol replay mixed incompatible Python lockfiles
- Symptom: all four replay jobs in44120184714 fail during dependency installation, before artifact admission or simulation.
- Root cause: one pip invocation combined project requirements (PyYAML6.0.3) and pinned Tiny Tapeout requirements (PyYAML6.0.2). Resolver correctly rejects the contradictory exact pins.
- Fix: keep project replay dependencies in the replay interpreter; install pinned Tiny Tapeout/LibreLane dependencies into a separate .physical-venv and invoke only the physical model-acquisition stage there. No dependency pins, physical inputs, netlist or acceptance gates changed.
- Checks: test_cache_final_protocols.py checks isolated installs and physical-stage interpreter; six tests and shell/YAML syntax pass. Pinned upstream requirements plus LibreLane dev4 resolve in a fresh-environment pip dry run. Actual replacement workflow remains pending.

### 2026-11-17 — Cocotb Make recipe interpreted test-selection regex as shell syntax
- Symptom:44122049305 passes physical artifact/model admission and netlist compilation, then every shard fails at vvp launch with shell syntax error near `(`. No protocol simulation executes.
- Root cause: Cocotb2.0.1 expands COCOTB_TEST_FILTER unquoted into its Make recipe. Raw regex alternation/parentheses reach the shell. Make also consumes the end-anchor dollar unless escaped.
- Fix: emit a shell-quoted, Make-dollar-escaped filter from the helper; keep the selected cases and strict XML aggregation unchanged.
- Checks: four regression cases pass each shard filter through actual Make-to-shell expansion and verify exact selected names. All10 focused tests pass. Separate actual Cocotb/Icarus13 minimal-harness runs execute exactly7/4/6/5 selected cases and pass strict XML admission. This harness checks runner plumbing, not design behavior. Real netlist replay pending.

### 2026-11-17 — Pin harness omitted promoted interface ports in Verilator regression
- Symptom: integrated unit44138150405 passes Python and Icarus jobs but Verilator stops compiling the pin harness after earlier suites pass. Missing bitsync_active/idle_next ports and a known width warning are fatal.
- Root cause: pin harness compatibility wiring did not include the newer ports; its Makefile did not include the existing reviewed lint annotations. PWD-based feature probing also used the invocation directory during initial root-level make -C evaluation.
- Fix: connect the added ports conditionally, derive idle_next using the same host-write timing contract as the chip, use CURDIR-based source/harness paths and include the existing narrow promoted_rtl.vlt annotations for Verilator. No RTL/config/official workflow or acceptance gate changes.
- Check: all60pin cases pass in each lean/full build under Icarus and Verilator (240executions, zero failures/skips). Physical input verifier remains green; actual result paths recorded in WORKLOG.

### 2026-11-17 — Official signoff reaches documented SRAM/Magic incompatibility
- Symptom: official44138149950 completes clean detailed routing, timing/electrical/antenna and matching LVS, then fails57923MagicDRC and10illegal overlaps.
- Root evidence: all57923text-report markers are inside the frozen SRAM;10feedback markers are obsm4-metal4in its power-column obstruction. Historical R3/R4 and competition-linked SRAM recipe document these limitations. Exact official routedODB/finalNL reproduce the prior qualified/replayed hashes. Geometry validity still needs fresh merged-GDS KLayout checking.
- Readiness gap: source integration preserved strict Magic gates but did not resolve this known macro checker incompatibility before the official run. Earlier clean OpenROAD DRC is not equivalent to full Magic signoff.
- Diagnostic: stock pinned KLayout DRC on the exact merged GDS, zero required; no physical edits, disabled main checks or official template changes. Five admission tests reject changed GDS/metadata, incomplete error inventories and markers outside macro. Actual artifact admission passes. No main signoff-policy fix or Phase2pass claimed yet.

### 2026-11-17 — Read-only KLayout helper omitted required output-directory creation
- Symptom: diagnostic44183621536 passes artifact/physical identity admission and PDK acquisition, then CLI rejects --force-run-dir because runs/official-klayout-audit does not exist. KLayout never runs.
- Root cause: helper omitted mkdir before the pinned LibreLane CLI invocation; the bootstrap helper already follows this requirement.
- Fix: create a fresh output directory before invoking LibreLane. Keep the exact source GDS, stock deck, checker and all main settings unchanged.
- Check: regression executes the CLI handoff under a validating stub requiring the destination directory, exact read-only flow and enabled KLayout error gate; all6focused tests pass. Fresh actual geometry diagnostic remains required.


### 2026-11-18 — Local check omitted internal suites and used retired source paths
- Symptom: `check_all.sh` reported success without running white-box tests when `test_internal/Makefile` was absent. Several Makefiles used the caller's PWD, while chip/L2 defaults depended on an old cache or `/tmp` candidate.
- Root cause: the aggregator was optional and never supplied; local source/model defaults were inherited from experiments rather than the maintained checkout.
- Fix: add a mandatory internal-suite aggregator, resolve paths with Make's CURDIR, use committed SRAM behavioral models, and default L2 to current src with a working-tree identity label. Retire CI's experiment-specific SRAM fetch.
- Check: the actual aggregator's L1 suites pass, both full/lean pin modes pass; model tests pass 335/335 outside the restricted sandbox. Full chip/protocol/rotation 28/28 and top-level 3/3 pass; hashed receipts are in repository_cleanup_20261118.json. No RTL or acceptance gate changes.


### 2026-11-18 — Internal GL target selected the RTL wrapper
- Symptom: the maintained internal GATES target paired a `tt_um_tripwire` submission netlist with `tb_chip.v`, which instantiates the RTL-only `trw_chip` module. The new Phase 3 replay exposed the mismatch during runner review.
- Root cause: the old experiment workflows overrode the source list; the standalone Makefile retained the RTL wrapper in both branches.
- Fix: select `tb_chip_gl.v` in GATES mode. Keep the official netlist and official workflow files unchanged.
- Check: the new EEPROM showcase compiles and passes on the exact official submission netlist (SHA-256 537f41ad...), using Tiny Tapeout Icarus 13 and the matching 89d42ee6 PDK. Final strengthened timing results are recorded in PHASE3_I2C_MEMORY.md.

### 2026-11-18 — I2C memory test controller checked period without mode-specific phase limits
- Symptom: the first 400 kHz stimulus used 62 high / 63 low clocks, giving only 1.26 us low instead of the Fast-mode minimum 1.3 us. The target passed it, but it was not a conforming Fast-mode waveform.
- Root cause: equal-duty stimulus rounded an odd period without applying the protocol's low-time minimum; Standard-mode START spacing also inherited a quarter-period default.
- Fix: use 60 high / 65 low clocks at 400 kHz and mode-specific START/STOP spacing. Enforce mode-specific high/low limits and ACK setup thresholds, including the first low phase after START; retain a valid 1 MHz / 260 ns high stress case.
- Check: eight transaction scenarios plus five independent controller timing checks pass; chip RTL passes all three corrected scenarios. The final official-netlist replay is recorded in PHASE3_I2C_MEMORY.md. No hardware or signoff change.


### 2026-11-18 — Phase 3 ACK setup oracle retained an interrupted low interval
- Reported by: the external review supplied by the user, checked against main 5bd91d0.
- Symptom: a sampled SDA sequence low/high/low before SCL rises was credited from the first low. The old checker accepted three reported setup clocks even though the final stable interval was only one clock. This is an oracle weakness, not an observed chip failure.
- Root cause: setdefault(first_low) was never cleared when SDA returned high; the high-phase check alone could not detect a low-phase interruption. Controller drive and additional SCL edges could also mask an invalid ACK window.
- Fix: restart the low timer whenever SDA is high or the controller stops releasing it. Freeze the measurement at the first SCL rise and reject subsequent rises, controller drive during ACK high, and high-phase data changes. Reserve one observation clock when converting the sampled interval to a conservative setup bound; retain the original protocol thresholds.
- Check: eleven adversarial/boundary cases cover interruption, late assertion, recovery with enough setup, short setup, extra clock edges and ACK-high instability. The final suite fails ten cases on the original checker and passes all eleven after correction. Full model/RTL/official-netlist revalidation is recorded in the updated Phase 3 memory report and its correction receipt.
- Scope: supersedes the Phase 3 ACK setup measurement interpretation. The checker did not exist at qualified Phase 2 revision e19556e. No Phase 2 RTL, signoff, official workflow or physical artifact is changed; functional peer/readback results are not silently reclassified as timing proofs.

### 2026-11-18 — Open: I2C memory late-byte STOP leaves subsequent address unaccepted

**2026-12-25:** `i2c_target.trw` does the same on the model. After a STOP that follows seven bits of a byte it does not acknowledge
the next address. It acknowledges the one after that.
`edid_monitor.trw` and `uart_spi_i2c.trw` use the same rules and do the same, on the model at 100 and 400 kHz.
`i2c_target_eeprom_guard.trw` does not. Its fix needs a second pin unit, and `uart_spi_i2c.trw` has none left.

- Symptom: after seven address or payload prefix bits, STOP preparation clocks bit eight; an observed STOP is followed by a new START, but the next address is NACKed. Reproduced on the independent model and pin-only RTL. Earlier incomplete-byte STOP cases and read bus-clear cases pass.
- Root cause: model-state tracing shows a pending low ACK surviving STOP/START and corrupting the next address's first bit. A separate Icarus RTL trace also confirms rem=1 across STOP/START and target low drive corrupting the next first address bit. The diagnostic asserts the failure mechanism, not successful recovery. Do not conflate an observed STOP in this case with a read-side requested STOP masked by target SDA drive.
- Fix: open. No RTL, architecture, firmware or physical-setting changes made. Immediate writes mean an eighth payload bit can commit data; recovery tests must not demand rollback of a completed byte.
- Check: diagnostic `RecoveryController('address', 7)` or `RecoveryController('write', 7)` followed by readback reproduces the gap; see [recovery report](reports/PHASE3_I2C_RECOVERY.md). The 22 passing recovery scenarios deliberately make no claim for this boundary. A regression asserting successful recovery is required with a future fix.


### 2026-11-18 — Guard prototype stalled delimiter delivery behind a memory routine
- Symptom: the initial firmware guard passed nominal recovery vectors but failed a minimum-idle, one-clock-shifted write STOP at1MHz/50%duty. It rejected the next address.
- Root cause: gating memory-lane delimiter consumption on rb==0 allowed a bounded routine to hold up a multicast delimiter, delaying later guard commands. A single select pulse also failed the late read-address/repeated-START boundary because transmit words can arrive after the pulse.
- Fix: separate firmware option uses repeated generic deselection pulses and urgent delimiter consumption while the routine continues. No RTL or architecture change; the original one-unit program's limitation remains documented.
- Check: restoring the rb guard in a scratch negative control reproduces failure; corrected firmware recovers. All190guarded model vectors, including30additional clock alignments, pass. RTL includes the formerly failing phase and twelve consecutive recovery cases. Exact-netlist replay status is in [the guard report](reports/PHASE3_I2C_GUARD.md).


### 2026-11-18 — Compiler reaction report omitted non-urgent selection competitors
- Symptom: the v0 report listed only earlier urgent slots as potential pre-emptors. An earlier non-urgent slot can win when no routine step is issuable; the list also included mutually exclusive states and token predicates. It was not an end-to-end timing certificate.
- Root cause: source-order enumeration of urgent slots rather than encoded readiness compatibility and both ISA priority modes.
- Fix: intersect readiness predicates and report both modes. Unsatisfied readiness and possible competitors do not receive finite delay guarantees. Keep end-to-end clock/channel/deadlock claims explicitly open.
- Check: 24focusedtests include a normal slot before an urgent one, flag/state/tag/head conflicts, CALL/RB, pending/output stalls and the guarded memory program. A10000snapshotcross-check validates readiness and selection against the independent lane model.597fullmodel/compiler tests pass; all22firmware image dictionaries are unchanged. See [selection report](reports/PHASE3_REACTION_SELECTION.md). No Phase2hardware/signoff claim changes.

### 2026-11-18 — New ACK target-enable monitor credited an interrupted low interval
- Symptom: during development, target drive at clock 16, release at 48, reassertion at 49 and ACK sample at 50 retained setup credit from clock 16. A synthetic negative control demonstrated the acceptance before correction. This is a new verification-helper bug, not an observed hardware failure.
- Root cause: measuring first target-low assertion instead of the final continuous low interval. A synthetic trace with a predeclared future sample also exposed a missing lower bound on the ACK-high observation window.
- Fix: restart the continuous-low timer on each release, freeze its value at the sample edge, and bound high-phase assertions from the sample edge onward. Retain one observation clock of reserve. The existing controller-released SDA oracle is unchanged.
- Check: interrupted-low negative control fails against the old helper and passes after correction; 22 monitor controls and all 716 Python tests pass. Final Icarus, Verilator and exact-netlist checks were rerun after correction; see [edge-budget report](reports/PHASE3_ACK_EDGE_BUDGET.md).

### 2026-11-18 — Compiler routine time estimate omitted a store rotation access
- Symptom: the memory store routine's report said at most 48 clocks without preemption, but the independent model and lane RTL observe 51 clocks from CALL selection to RET completion at the unfavorable rotation phase.
- Root cause: `4 * max_steps + 8` treats ST as one execution step without separately budgeting its data-write SRAM access. Correct execution-step counts do not establish elapsed time.
- Fix: decode emitted straight-line routine words and budget entry reads, fetches, data reads and writes separately. Report `4 * accesses + 3` with explicit running/no-reflex/no-host assumptions. Refuse elapsed-clock bounds for unchecked control flow, output waits and other unsupported operations; preserve step counts and compiled images.
- Check: 6,144 independent model runs cover both firmware variants, three routines, all four rotation offsets and all 256 pointers. Each RTL simulator checks 96 cases and exact SRAM-access counts; report regression requires 51 rather than 48. An unlimited urgent-reflex negative control demonstrates that interference invalidates the conditional guarantee. See [service report](reports/PHASE3_MEMORY_SERVICE.md).

### 2026-11-18 — SPI memory first reply can advance on the final header fall
- Symptom: an immediately preloaded first reply loses its first bit when the last address/dummy falling edge occurs before the data phase. The first returned byte is shifted despite correct SRAM contents.
- Root cause: no previous linked byte is awaiting its final edge at the beginning of a memory response. Preloading before the header's final falling edge makes that edge consume a data bit. Ordinary subsequent linked-byte continuation has a different boundary state.
- Fix: firmware sends existing CTRL WAIT-for-fall before the first data token; READ waits after address fetch and FAST_READ after its dummy byte. No hardware or pin-unit timing rule is changed. SCK must meet the documented firmware speed limit so WAIT is armed before that edge.
- Check: replacing only the test instance's WAIT constant with immediate SYNC reproduces the read-data mismatch; the production firmware passes the independent byte/bit oracle at the tested rates and abort boundaries. See programs/spi_target_flash.trw and tools/kernels/tests/test_spi_flash.py.

### 2026-11-18 — New ROM peer retained a low output after disconnection
- Symptom: review of the new overdrive test peer found that marking it absent returned a released level but did not update its stored drive property. A caller resolving the bus through that property could retain a preceding low.
- Root cause: the absent-peer branch updated time/history without releasing stored output state. Existing absence cases disconnected from idle and did not expose the discrepancy.
- Fix: release both the return value and stored drive state on the absent path. Caught before publication; no chip/firmware failure is claimed.
- Check: a synthetic previously-low disconnection case now requires both values to be1. Final model and both RTL/netlist runs use the corrected peer; ideal disconnect remains outside any real-hardware claim.

### 2026-11-18 — Stock 1-Wire decoder measures recovery from a synthetic reset endpoint
- Symptom: unmodified standard/overdrive captures decode the entry and both ROMs correctly but emit one recovery warning after the overdrive reset.
- Root cause: installed onewire_link replaces its last rising-edge timestamp with the end of the48usreset-high window, then applies its1usrecovery check to that synthetic timestamp. The actual line rose28.48usbefore the next slot; the decoder instead reports0.5usafter its invented endpoint.
- Disposition: retain the stock decoder, warning and waveform. The actual reset-high interval48.5usand real recovery28.48usmeet the declared timing. No firmware/gate/decoder suppression was applied.
- Check: Verilator/Icarus captures are byte-identical. A standalone ideal waveform with28.5usactualrecovery/48.5usreset-high reproduces the warning; one additional high microsecond removes it. Source and control hashes are recorded in the overdrive receipt/report. This is a specific verified decoder limitation, not a general warning waiver or hardware-failure claim.

### 2026-11-19 — Fast recorded SPI traffic outruns live host forwarding
- Symptom: the first complete CC1101 recording replay returned F5 00 36 34 on RTL, while sigrok decoded F5 00 36 3A 34. UART and I2C recordings passed. The initial model drained every clock and missed the host-service constraint.
- Root cause: the one-slot live forwarder couples wire reception to the bounded, slower HOST_OUT path. A one-token model with 1120-clock service reproduces the exact missing3A and RX OVERRUN; changing only service to every clock returns all five bytes with no overrun. This is a service-contract failure, not evidence of an SPI sampling defect or an exact timing equivalence of the simplified host model.
- Fix: `spi_capture.trw` stores up to64decoded bytes using existing SRAM routine instructions, with no live host output. Host reads the buffer after traffic. No waveform slowdown, new hardware, ISA change or gate relaxation. UART/I2C retain live host service in their passing scopes.
- Check: the original fast/slow-service counterexample remains in `test_spi_capture.py`; bounded capture tests cover0/1/64/128input bytes, no wrap, and unchanged entry/routine words. Real-capture replay, simulator status and source hashes are in the recorded-capture report/receipt. Capacity overflow remains a documented limit, not silently discarded evidence.

### 2026-11-19 — New L4 VCD writer omitted recorded trailing idle duration
- Symptom: the new two-lane loop tests returned all bytes correctly, but sigrok omitted the last UART byte and final I2C STOP from the new test capture.
- Root cause: the transition-only writer stopped at the last changed level, without emitting the actual final sample timestamp. A constant idle tail was simulated but absent from the file's duration.
- Fix: serialize the final timestamp at the actual captured sample count, matching the established chip recorder. No signal edge, clock pulse, payload, firmware timing or extra simulated idle was added.
- Check: required sigrok decodes both UART directions, both SPI directions and I2C writes/reads/START/STOP for every baseline and idle-seeded model run and all chip cases. Last-frame equality and marker counts catch the original truncation. This was a test-recorder issue caught before publication, not a chip failure.


### 2026-11-19 — Open: BITSYNC readback and frame-start status can coincide in a native replay

**Fixed in the Verilog** by `acb82943` (2026-12-03), which is in v1.1.0.


- Symptom: the qualified full pin-unit formal task fails the existing `st_clash` assertion. A compact11-clock replay on unmodified RTL with qualified cache parameters fires the same assertion at cycle9, with `rb_ev=1`, `sync_ev=1`, and combined overrun0. Source/fixture/log evidence: [integration report](reports/PHASE3_FORMAL_PIN_UNIT.md), phase3_pin_unit_status_replay_result.json.
- Root cause observed: two status intents feed a one-intent `st_new`/priority-data path; the assertion assumes they cannot coincide. Whether the exact command/configuration sequence is excluded by the intended admission contract is unresolved. This is an open RTL/assertion/contract issue, not a confirmed supported-protocol or silicon failure.
- Check that caught it: actual full-unit ABC PDR with native assertions retained, followed by `python scripts/replay_pin_unit_status.py` on original RTL. Earlier examples violated period/live or idle/stuffing premises; the retained later replay uses no stuffing, DELIM0, boundedSJW and IDLE_BITS1. Raising only IDLE_BITS to4 removes this particular finite failure, without proving a general restriction/fix.
- Coverage/status: fixture and diagnostic runner reproduce assertion failure plus the idle4control; full/BITSYNC proof and F-CHAN-4 remain open. No hardware fix, assertion suppression or architectural restriction adopted. Next: review command/configuration admission, minimize the competing status sequence, and either establish its contract exclusion or prepare a generic loss-accounting fix with physical requalification if needed.


#### Follow-up: minimized P26 loss-accounting defect and non-adopted repair

The [four-token reduction](reports/PHASE3_STATUS_MERGE_CANDIDATE.md) resolves the earlier admission question for the retained case. LINE arbitration, DATA, SYNC, DATA are all taken under P25. At clock9 the prior bit sample and new frame start share a clock; the producer is blocked and pending status empty. Readback wins the one buffer entry, frame-start status is lost, and OVERRUN remains0, contrary to P26. Neither a protocol-specific restriction nor removal of the failing assertion is an adopted solution.

A scratch generic merge patch preserves multiple intents until capacity allocation, retains the second status when output plus existing buffer permit, and flags excess loss. Two replays and64reference-matrix combinations pass; three corrupted variants fail. Existing FULL1pin suites pass60/60on Icarus and60/60on Verilator. Source hardware unchanged; candidate has no new registers but logic/timing/area costs are unmeasured. D-192records the prototype. Full formal/integration and physical requalification remain required before adoption; fix commit remains none.

D-192formal follow-up: the independent queue oracle now passes unbounded on both the source-extracted candidate cone and actual qualified-cache full unit, with bounded reachability. The original cone and three corrupted candidates fail with witnesses. [Formal evidence](reports/PHASE3_STATUS_MERGE_FORMAL.md) does not adopt the patch or alter the qualified source; physical requalification remains required.

D-192regression update: candidate now passes55/55selected whole-chip protocol/Phase3/metamorphic checks under Verilator with required independent decodes. Combined with the two unbounded proofs and prior pin suites, it is ready for physical evaluation. No main-source fix or new GDS result yet.

### 2026-11-19 — Physical-screen draft assumed historical paths not produced by stock tools

- Symptom: the initial, unlaunched screen draft would have required absent src/signoff.sdc and placed diagnostic configs under runs/audit, breaking their dir:: source/macro resolution.
- Root cause: a historical experiment supplied its own SDC; the current official config generator does not. LibreLane resolves dir:: paths relative to the config directory, so moving a merged-config copy changes their meaning.
- Caught by: inspection of the pinned official Project.create_user_config/create_merged_config implementation and the native config-loading convention before any physical workflow launch.
- Fix/coverage: explicit wrapper sources the pinned stock base.sdc, rejects custom constraint policies, and diagnostic configs stay in src/. test_signoff_audit_uses_stock_base_instead_of_missing_generated_file and test_diagnostic_configs_preserve_source_relative_path_resolution cover both assumptions. CI-helper suite49PASS. This was a draft tooling defect; no physical run failed and no hardware/configuration gate was changed.

### 2026-11-20 — Candidate formal runner silently reversed an already-applied patch

- Symptom: candidate formal run 44672634769 failed the status-queue safety proof.
- Root cause: GNU patch batch mode detected an already-applied patch and automatically reversed it. A scratch experiment reproduced the reversal byte-for-byte to the known unfixed source.
- Fix and coverage: both candidate formal runners bind source and patch hashes to the reviewed receipt, select forward or reverse explicitly in an isolated directory, and verify the resulting hash. The baseline control still proves against the known unfixed source. The queue and integration suites were rerun with both input source variants.

### 2026-11-20 — ACK monitor helper lost its native default

Unit run 44787221018 recorded 22 TypeErrors after the scheduler-aware change made fire_period a required argument. Existing synthetic ACK monitor tests call contracts(program) and exercise native timing. Restored the native default while whole-chip scheduler tests continue to pass their cadence explicitly. The 22 monitor tests pass with either environment cadence, and the 41 compiler response tests pass.

### 2026-11-20 — Delimiter monitor read cadence from absent synthetic lane

Nightly 44793036354 caught five synthetic delimiter tests failing with AttributeError. The monitor read scheduler cadence directly from lanes that the synthetic fixture deliberately omits. It now accepts explicit cadence, defaulting to native for synthetic callers. Chip workloads supply the actual cadence. The combined synthetic monitor suites pass 32 tests, and the fallback delimiter/recovery suite with its synthetic controls passes 230 tests.

### 2026-11-20 — SRAM and pin configuration writes lack the documented halt guard

**Fixed in the Verilog** by `acb82943` (2026-12-03), which is in v1.1.0.


- Symptom: the F-HOST-1 hardware property cannot be claimed for SRAM and pin configuration under arbitrary host writes.
- Root cause seen in source review: the slot write decode checks the addressed lane's RUN bit. The SRAM request capture and pin configuration write decode have no RUN check, although ARCHITECTURE §9 requires the affected lane to be halted. A normal host loader can obey the ordering contract.
- Caught by: review of `trw_host.v` write decode and host SRAM request capture against F-HOST-1. A scratch Icarus test at the decoded SPI boundary set both RUN bits, verified that a slot write was blocked, and observed the pin configuration strobe and host-slot SRAM write. A chip-level replay using the SPI pins also read back the written SRAM word and observed a pin-config strobe with lane 0 running, while the slot strobe stayed low.
- Status: open. Determine the policy for shared resources before changing host RTL or the contract, and keep the qualified physical baseline intact pending requalification.

### D-192 RX proof harness used the pre-sharing pin interface

Candidate-branch formal run 44871062203 stopped with an elaboration error in RX safety. The standalone proof wrapper still connected `b_prev` after the B-edge candidate moved edge formation to the pin unit. Commit 6a33678 adapts the scratch harness to either interface and derives the candidate edge inputs from the same symbolic current and previous pin levels. Both interfaces pass safety and reachability, and all five existing fault controls still produce counterexamples. This fix changes only proof tooling.

### NEC L3 capture probed the wrong pad bus

The NEC repeat test drove ui0 and checked the resulting EVENT, but its unused capture probe read bit zero of the bidirectional pad bus. The test now records ui0 and checks the captured repeat with the installed sigrok NEC decoder. The EVENT check remains in place.

### Host halted-write requirement and RTL disagree

**Fixed in the Verilog** by `acb82943` (2026-12-03), which is in v1.1.0.

The F-HOST-1 review found that the host decoder gates slot writes with the
target lane's RUN bit, but pin configuration strobes and host SRAM requests
have no equivalent RUN check. A scratch Icarus SPI probe using the native
host harness ran lane 0, confirmed its slot write was dropped, observed a
pin configuration strobe, and read back a newly written SRAM word while
lane 0 was still running. This reproduces the mismatch with Architecture
§9. F-HOST-1 stays open. No fix has landed. Before changing hardware,
identify the affected lanes for shared SRAM and pin units and audit any
existing firmware that writes these resources while a lane is running.

The follow-up audit found that `tools/host/host.py:load_sequence` halts all
lanes before pin configuration and SRAM initialization, then starts the
loaded lanes. The independent model accepts direct SRAM writes during
RUN, consistent with the reproduced RTL behavior. The loader and direct
register interface therefore exercise different policies. A global halt
guard would enforce a conservative policy for shared writes, but it
would affect direct SPI clients and needs a contract decision plus fresh
hardware qualification.

### Basys 3 reset reaches the BRAM enable asynchronously

Vivado 2025.2 DRC REQP-1840 flagged that the async-assert reset synchronizer
fed the block RAM enable through the SRAM wrapper. The board adapter
follow-up adds a synchronous core reset stage and retains immediate pad
disable in reset. The behavioral board smoke passed. A fresh routed
Vivado run is pending to verify removal of the warning and retain timing.

The routed reset follow-up completed with zero DRC findings and no
REQP-1840. The 50 MHz timing report and bitstream hashes are recorded in
the Basys 3 evidence report.

A direct model probe distinguished the two cases. With lane 0 running,
the model rejects a pin-configuration write while the native SPI RTL
emits its write strobe. Both the model and RTL accept and return the
new SRAM word. Pin configuration therefore already has a model/RTL
mismatch. SRAM requires a shared-resource policy decision in addition
to any RTL and model update.

A scratch all-lanes-halted guard passed an Icarus SPI check for halted
pin configuration and SRAM writes, rejection during RUN, live SRAM
readback, and writes succeeding after halt. The same test fails on
native RTL at the live pin-configuration strobe. The prototype also
suppresses and discards a pending SRAM write if RUN is asserted before
its rotation slot. The SPI check does not exercise that pending-write
race. This is evidence for a possible policy, pending review of the
shared-resource contract and physical qualification.

A separate induction check abstracted decoded SPI commands and proved
that the scratch guard suppresses live pin strobes and SRAM write commits.
It also proved that a pending write observed during RUN is cleared by the
next clock. Removing the discard branch produced a counterexample in the
three-step check. This extends the scratch evidence while the policy is
under review.

The audited SRAM test writers initialize memory before RUN or after
reset. The chip-level rotation test does depend on live host reads while
lane routines use SRAM, and it passed on the scratch halted-write guard.
No audited production loader depended on live SRAM writes. This audit
covers the checked-in loader and named tests, with arbitrary external SPI
clients still outside the evidence.

### December 3 follow-up on shared host-write enforcement

**Fixed in the Verilog** by `acb82943` (2026-12-03), which is in v1.1.0.

D-193's all-lanes-halted shared-write policy was approved. The guard,
matching independent model and policy-aware tests are staged on
tripwire/host-halt-policy and included in the isolated combined
physical candidates. Both formal parameter profiles, guard-removal
controls, host SPI tests, protocol replay and SRAM rotation passed.
The issue stays open on main until adoption and physical qualification.
The original one-unit I2C STOP recovery limitation remains documented;
the guarded firmware is the qualified recovery personality.

### December 3 — Merged-output candidate missed strict CI interface checks

Symptom: lint47197304817 and both RTL jobs of unit47197304710 fail. Root cause: old cached levels are intentionally unused in merged-output mode; the pin testbench also omitted the new bitsync_next input. Exact-chip strict lint and the unit build caught these issues before any failing functional assertion. The candidate explicitly accounts for retained alternate-mode wires, and the compatibility harness detects the new interface, supplies the post-write mode and enables the production merged/cache parameters. Lean/full local Verilator suites each pass60/60, with zero failures/skips. Required CI rerun remains pending.

### December 3 — Updated official engine rejects conservative SRAM LEF obstruction overlaps

Symptom: official GDS47197304610 stops at GeneratePDN, with PSM-0069 VPWR and four PSM-0043 SRAM Metal4 overlap markers. Root cause: the dev4 screen and the now-dev8 official action use different physical engines/PDKs; the newer checker rejects the full-height stripes crossing conservative LEF OBS bands. Actual GDS geometry checks find those four apertures empty with0.21µm clearance. D-196 proposes a separately generated LEF, retaining vendor files and all checks. Local geometry/fault controls cover the proposed correction; actual current-engine PDN and full official signoff are still required.

### December 3 — Historical status proof fixture was coupled to current production RTL

Formal47197304687 failed at the original source-hash guard before reaching the candidate queue proof. The historical failing-control reconstruction incorrectly assumed the current checkout was one of two old source hashes. Keep the original source as a hash-checked immutable input fixture and prove the actual current queue separately. Original failing baseline and three semantic mutations remain required counterexamples. Exact candidate queue proof/cover and full/lean unit integration proof/cover pass locally; CI rerun pending. This is a runner binding defect, not a newly observed proof counterexample.

Formal rerun47200778731 passed the queue proofs but exposed an omitted
formal_pin_unit.proof_inputs helper during branch publication. Copied the
matching maintained helper, added an import/interface packaging regression,
and reran the branch's own integration CLI: full/lean proof and cover all
pass. This was a publication dependency error; main helper and RTL are
unchanged. Current maintained helper suite passes67/67.

### December 3 — Read-only timing audit requested a Docker TTY in CI

Audit47231546777 stopped before STA with `the input device is not a TTY`.
LibreLane's eager --dockerized callback runs before later options, so putting
--docker-no-tty after it does not disable terminal allocation. Reuse the
existing screen invocation helper, which puts no-TTY first. Corrected the
same ordering in the unused standalone PDN diagnostic. Official GDS and its
signoff results are unaffected; no timing result came from this failed audit.

### December 4 — Integration proof did not select the candidate's merged-output parameter

Review found the historical qualified pin-unit task list enabled three
cache parameters but left new USE_MERGED_LEVEL at0. The previous proofs
therefore covered queue/sticky behavior in the retained separate-output
configuration. The maintained runner now selects merged outputs for all
four qualified full/lean proof/cover tasks when that RTL interface exists,
with an explicit static next-mode/cache premise. All four pass locally on
exact official source54ec314. Separate native mode correspondence and
output transformation proofs pass for full/lean, and all three semantic
fault controls produce counterexamples. No hardware bug, RTL change or
physical rerun is implied; this corrects verification coverage and scope.

### December 4 — Main integration omitted policy-aware host tests

Unit47246278322 failed both Icarus and Verilator at test_host.test_write_decode: the test ran lane0 and expected a pin-config strobe, which the approved D-193 all-halted policy correctly blocks. The matching model/RTL were adopted but the already-tested host-halt-policy branch changes to this older L1 suite were omitted. Restored the negative running-write check and positive halted-write check for pin configuration, and the SRAM refusal/readback/no-deferred-write/halted-write checks. All7host cases pass on both simulators with no skips; [receipt](reports/phase3_host_policy_ci_regression.json). No hardware, configuration, official workflow or acceptance gate changed. The new unit CI run remains required.

### December 4 — Current status of adopted physical fixes

D-192 status preservation, D-193 shared-write enforcement and D-195 merged outputs are adopted on main at aa4a243, with D-196 derived SRAM abstract/config. The exact physical inputs passed official 47200778860 and both routed replay suites before adoption. Main formal 47246278262 and source-bound acceptance review now pass. Main official 47246278170 is still running; full unit acceptance requires the policy-aware test follow-up 258f1f4. Historical candidate/pending statements above describe their earlier checkpoints, not a new unresolved RTL counterexample. The documented one-unit I2C STOP-recovery limitation remains outside the guarded showcase scope.

### December 4 — Reader documentation overstated response timing and hid current status

The introductory guide claimed a universal seven-clock wire response; the physical guide and navigation also retained old qualification, PDK and FPGA-plan descriptions. These were explanatory documents that had accumulated Phase 1/2 statements without the later conditions and results. The pre-Phase 4 review caught the mismatch against the architecture, current receipts and check IDs. The introduction now states scheduling/output premises, the GL instructions select matching PDK models, and current evidence is separated from historical reports. The [review](reports/REPOSITORY_REVIEW_20261204.md) records the changes and link/source validation. No new RTL fault is inferred and no timing or acceptance gate was changed; wording was checked against the contract rather than treating a prose edit as a hardware test.

### December 4 — Main replay inventory count copied from candidate prose

The repository review found recent prose reporting 180 software inputs for main replay47269784558. Its actual source-bound receipt contains185entries;180belonged to the older candidate replay. The validation iterated the entire actual dictionary, so this was a reporting error rather than skipped input checks. Current prose now uses the receipt count, and the cleanup validation receipt derives its counts from the dictionary. No stored replay receipt was rewritten and no new test run is claimed.

### December 4 — UART fault-control witness conversion crashed

The new UART program-service check rejected a deliberate missing-dequeue mutation,
but ABC's subsequent `yosys-witness aiw2yw` conversion raised an AssertionError.
The runner correctly rejected the resulting ERROR instead of crediting a fault
detection without a trace. The installed tool's witness conversion was the
failure; no native RTL failure was observed. The native unbounded PDR proof is
retained, while this bounded negative control now uses SMT BMC at depth 16.
The rerun returns FAIL with a VCD at step 10. The runner requires both the
expected status and an actual counterexample; see the
[service lemma report](reports/PHASE4_UART_SERVICE_LEMMA.md).

### December 4 — Mixed Verilator counters mislabeled as line coverage

The first local coverage summary called unfiltered LCOV DA coverage line coverage
and reported94.23%. Inspection found uncovered signal declarations: the native
combined export included toggle/expression counters in its DA rows. This was a
reporting error, not a design failure or gate pass. The collector now filters by
native counter type before conversion, retaining all line/branch basic-block
source spans and zero-hit points. Correct chip baseline is915/987(92.71%);
passing component runs raise the combined result to984/987(99.70%). Tests ensure
toggle/expression hits cannot cover an unexecuted block, repeated instances do
not inflate the denominator, unknown formats are rejected, and failed/skipped
or missing parameter variants cannot count. See the
[coverage baseline](reports/PHASE4_COVERAGE_BASELINE.md).

### December 4 — I2C formal driver added one clock to phase minima

Review of the new ACK proof found that its phase counter changed level at
`age >= minimum`, producing minimum+1 clocks. This was a harness error, not
an observed RTL failure. The driver now uses `minimum-1`; a VCD checker measures
actual external SCL edges and rejects mismatched durations. Both native profile
proofs pass at exact declared minima (65/30 and 25/13 clocks for low/high).
Covers require the latest allowed command delivery, eight clocks into the
preceding high. Suppressed ACK and early-release controls still fail with
concrete traces, now at steps 40 and 44. Four checker tests include altered
phase-duration rejection. See the [I2C report](reports/PHASE4_I2C_ACK_HOLD.md).

### December 4 — New functional CI selected an incompatible bundled Icarus runtime

The new phase4-functional run47422478327 passed both Verilator jobs but both
Icarus jobs exited before simulation. The artifact logs show OSS CAD Suite's
bundled libm lacks GLIBC_2.38 required by hosted Python3.11.18. System Icarus was
present locally but not installed in the new Ubuntu job, so identical PATH
ordering selected different runtimes. No RTL test failure occurred. The workflow
now installs system Icarus and asserts /usr/bin/iverilog and /usr/bin/vvp are
selected, matching the existing unit CI environment. Failed logs are printed on
step failure as well as uploaded. Local system-Icarus and Verilator lane/channel
and full-pin checks pass; follow-up remote CI is required. Official workflows
and hardware are unchanged.

### December 4 — UART composition startup premise needed an explicit third quiet clock

The full-fabric UART service fixture initializes through boot 3, while the
receiver cadence lemma explicitly guaranteed only two quiet startup clocks.
Review caught this missing premise link; no native receiver failure was observed.
The receiver actually needs much longer to complete its configured frame. Its
lemma now explicitly proves three quiet clocks, and both composition and the new
acceptance checker reject a weaker startup guarantee. The complete native proof
chain, negative controls and full-chip 256-frame witness pass again. See
[UART acceptance](reports/PHASE4_UART_ACCEPTANCE.md).

### December 4 — Native Verilator toggle export had already merged instances

The initial toggle review preserved exported hierarchy keys but described them
as physical-instance identities. The raw chip data contains wildcard names such
as `g_unit[*]`. Inspection of the installed runtime's coverage writer and
`combineHier` shows that it merges counts across instances unless per-instance
export is forced. Counts were correct; the scope description was too strong.
The report now calls these native groups, records 12,482 wildcard direction
points in the chip dataset, and makes no per-instance closure claim. Component
datasets have no wildcard points. Tests reject cross-group direction pooling
and explicitly identify collapsed groups. No counter or gap was removed; line
coverage is unaffected.

### December 4 — SPI firmware draft needed a completion barrier and RX selection

The new multi-mode/word-size firmware draft passed its payload checks but a
prequeued CS change could run before the final clock edge in CPHA=0 modes. A
model assertion caught the non-idle clock at CS rise. A SYNC token on the shared
output now waits behind the native clock burst before the next word/CS command;
removing that barrier in a scratch image reproduces the assertion failure.

Native simulation then caught a mode-3-only receive shift: RX counted the
startup transition to idle-high before CS asserted. The model's direct image
load did not expose that native live/ownership sequence. RX is now qualified by
CS, and all mode/word-size cases pass on both RTL simulators. Qualified-netlist
replay is tracked separately. The independent edge oracle and expected payloads
were retained. These are new firmware initialization/ordering fixes; baseline
RTL and the original controller program are unchanged.

### December 4 — First local gate replay selected an older cell-model cache

The new SPI matrix passed with the correct official netlist but an older local
standard-cell Verilog cache. Post-run hash comparison found the model differed
from the qualified replay; that result was not accepted. Stopped only the
follow-up UART GL process using the same mismatched cache. Downloaded the exact
PDK revision recorded by the qualified replay and checked both standard-cell
and UDP hashes, plus both SRAM behavioral models and the official netlist.
A new preflight rejects mismatched physical inputs, netlists or any model before
acceptance; five tests include the older-cache failure. Correct-model replays
use separate output paths, preserving the rejected diagnostics. No signoff
setting, hardware source or official workflow changed.

### December 4 — Arbitration draft did not enforce STOP-to-START bus-free time

A queued retry could lower SDA too soon after the winner's STOP. The first draft
advanced a stale pin cursor with GAP; a later SYNC then re-anchored immediately,
cancelling the intended wait. Pin-level capture assertions caught the short
interval. Recovery now re-anchors before a timed released level and waits for
its completion through output handshakes. All eight loss positions at both
settings pass model and both RTL simulators, with measured tBUF and independent
recovery decoding. Qualified gate replay remains pending. This affects only the
new firmware draft, not the qualified RTL or original controller image.

### December 4 — Multiword proof draft shadowed its word-count parameter

The SPI runner extension reused `words` for compiled slot/constant values. The
native two-byte harness was generated, but the later cover-depth branch saw a
list instead of the requested count. Generator review caught the retained
single-byte cover depth before publication. Separate `slot_words`/`word_values`
names preserve the requested count. Two tests build the real one/two-byte
problems without launching a solver and check sample counts, input shape and
cover depth. The existing one-byte proof, covers and wrong-bit control pass
again. The optional two-byte maintained rerun is still timing out and is not a
new required CI gate or a completed L5b claim.

### December 4 — Stretched clocks and queued START shortened firmware timing

Normal-traffic tests found that the arbitration draft measured SCL-high from
its release command rather than the observed rise. Long stretching therefore
shortened the actual high interval. A raw host STOP followed immediately by
START also exposed missing bus-free spacing and SCL starting before the queued
SDA START completed. Existing WAIT_RISE, timed GAP and output-completion
handshakes fix these firmware issues. The independent edge oracle checks low,
high, cycle, data setup, START hold, STOP setup and bus-free limits. Deliberate
removal of either ordering fix fails model controls. Final model tests and
35/35 native checks on each simulator pass; final qualified replay is pending.

The same oracle found that the original controller's explicit PERIOD=124 has
a 62-clock low phase, below Fast-mode's 65-clock minimum at 50 MHz. Its default
is now 130; the legacy explicit-124 stress fixtures retain their limited scope.
These are firmware/test findings, not defects in the qualified RTL.

### December 4 — Conservative ACK composition exceeded an earlier proof window

The first-address fabric bound is six clocks from RX publication to command
availability. Adding the assumed three-clock wire RX path gives nine, whereas
the earlier transmitter lemma admitted command delivery only through eight.
The premise audit caught that mismatch. A separate native proof now covers
nine clocks with the original setup/hold profiles, reachable endpoint witnesses
and a suppressed-command counterexample. Wire RX itself and later transaction
composition remain open; isolated lane bounds are not promoted into a complete
protocol theorem.

### December 4 follow-up — Two-byte SPI proof now has stable decomposition

The earlier optional maintained proof timeout is resolved by a separately
proved publication-timer refinement and additional asserted monitor invariants.
The two-byte native proof, covers and wrong-bit control pass; an undersized
timer also has an actual counterexample. This supersedes the timeout status
above without extending the theorem to arbitrary host timing or CS changes.

### December 5 — RX cover search spent its budget on paused schedules

The first receive-side proof passed unbounded safety, but its unconstrained
pause schedule made incremental SMT reachability exceed the 180-second budget
before completing the two-word witness. The maintained runner keeps arbitrary
pauses in safety and uses a fixed admissible fastest schedule only for covers
and fault traces. Both covers now finish at step 170; three fault controls each
have an actual counterexample. The premise audit rejects a fixed-witness define
in the safety task, missing covers or absent fault witnesses; seven additional
tests exercise those checks. This is a verification-runtime issue, not an RTL
failure or a weakened program/physical acceptance gate.

### December 5 — Combined ACK/RX proof needed inductive state relationships

The combined native TX/RX PDR searches exceeded the local solver budget.
Induction diagnostics showed unreachable states, including seven collected bits
holding an eight-bit value, stale NACK echo and a response queue inconsistent
with the driver phase. These were not reset-reachable chip counterexamples.
Some diagnostic trace emission also ended with a solver sort error; those runs
are rejected, not accepted as proofs or fault controls.

Added asserted monitor-width, phase, queue and native frame/TX relationships.
Read-only ports expose state only in scratch proof copies; removing the added
exports restores each original file exactly. Safety now passes base case and
induction. Both complete-transfer covers and reset-reachable self-echo/ACK-drive
fault controls pass their expected outcomes. The audit rejects missing induction,
changed functional text, narrowed delivery windows or incomplete witnesses.
No RTL, contract, signoff gate or physical configuration changed.

### December 5 — Coverage baseline copy has a local-evidence annotation

The new component reviewer initially required byte-identical local and committed
baseline receipts. The committed copy includes an explicit `evidence_kind` label
stating that it is local Verilator evidence, not CI; the underlying source,
artifact and result data are identical. The reviewer now allows only that exact
documented annotation and rejects any other difference. A negative test mutates
source hashes, artifact hashes, counts and the evidence label. Historical raw
data stay unchanged, and no current-firmware equivalence is inferred from them.

### December 5 — Unrestricted SPI abort experiment omitted event-service limits

An exploratory extension of the repeated-transfer formal harness allowed CS to
select and deselect one clock apart, before any data bit. Native U0 generated
both events, and the bounded producer could overrun before the compiled lane
drained them. Z3 BMC reproduced the overrun in 16 steps. The earlier PDR attempt
also rejected the assertion, but its witness converter errored; that run was
not accepted as a counterexample or proof.

The invalid claim was an unconditional no-overrun/sample theorem for that
unrestricted environment, not an observed violation of the RTL's bounded-buffer
contract. The maintained accepted theorem covers complete bytes with explicit
setup, tail/gap and HOST_OUT readiness premises. Its `fast_cs_abort` control
preserves the broader environment and must produce an actual FAIL/VCD.
Partial-byte abort/recovery remains outside acceptance; no hardware, firmware
or specification change is made to hide this limit. Reproduce with
`scripts/formal_spi_transactions.py`; see `PHASE4_SPI_TRANSACTIONS.md` in reports.

### December 6 — First-address proof startup and release premises

The first integration draft reset for one clock while its synchronizer and
edge-history registers were still uninitialized. A native framing invariant
failed at step 11; a Z3 BMC VCD confirmed the startup mismatch. The harness now
holds reset through four quiet clocks and loads all four compiled registers
after reset before activation. A generator regression checks that ordering.
This is a harness issue, not a qualified RTL defect; final integration safety
still times out and is not accepted.

The first timestamp-equivalence draft allowed an output release to disappear
between EVAL reservation and EXEC without any sequence change. The native
`load_full` assertion failed at step 10 in both copies. The actual static
blocking fabric cannot revoke release that way. The maintained relational
proof states monotonic release until sequence change; its native safety,
polarity covers and DATA/polarity mutation controls pass. The integration
harness asserts that release premise on its actual fabric instead of assuming it.

### December 6 — Faster arbitration recipe misses its WAIT edge

A model-only PERIOD=50 exploration using unchanged normal/loss oracles fails
four normal cases and all eight loss/recovery cases. In the traced normal case,
SCL rises at sampled clock 149, the synchronized rise is visible at 152, and
U1 WAIT_RISE is armed at 160, after that edge. It then waits for another rise
and produces no reply within 20,000 clocks. The original PERIOD=124/130 controls
still pass; this does not invalidate the accepted finite matrix or establish
1 MHz arbitration. The gap is retained in the protocol-matrix audit. No RTL,
oracle, requirement or acceptance threshold was changed to hide it. A general
firmware schedule that arms waits before edges remains needed before new
native/qualified rate evidence can be accepted.

### December 6 — First-address proof helper and ROM induction state

The draft equated saturating final-bit phase age with nonsaturating response
age. The exact-driver monitor produces a reset-reachable step-119 counterexample
on an allowed final-bit pause. Its independently proved replacement is
`age == min(response_age, 3)` before byte completion; the nine-clock ACK deadline
is unchanged. See the driver-monitor report and source-bound control receipt.

Induction also assigned arbitrary stable values to initialized firmware ROMs,
including a CALL absent from the loaded program. The draft now asserts every
compiled slot and constant value, retaining the original initialization and
base checks. A later induction witness exposed unconstrained TX cursor history;
read-only cursor bounds are asserted rather than assuming immediate readiness.
These are proof-harness issues, not qualified RTL defects. No integrated proof
is accepted from these corrections alone.

### December 6 — ACK draft driver helper and driver-only covers

Extending the final address high phase to thirteen clocks while retaining a
saturation-at-three helper causes a real fixed-schedule failure at clock 119.
The exact new driver independently proves saturation at twelve; the ACK deadline
and waveform oracle are unchanged. Old traces remain under ignored build output.

Initial ACK covers reached driver DONE without depending on the native ACK.
Cone/VCD inspection found missing native observations. Those covers were rejected;
maintained cover goals require decoded address/ACK, actual command consumption
and a sticky native-wire monitor. Independent SDA/SCL decoding now checks three
real actual-L1 traces. Checker controls reject wrong ACK, command/release or own-
ACK publication, incomplete clocks and driver-only VCDs. No qualified RTL bug is
claimed. Symbolic ACK safety remains unaccepted despite passing finite witnesses.

A separate induction witness let native output state start low while guard C_OE
hid it, becoming visible at guard release. Read-only native level/quiet state
relationships are now asserted in the composition prototype. Timeout/induction
and witness-converter errors remain research output, not accepted chip failures.

### December 6 — Command-composition receipt and history corrections

The first native command-consumption draft bound only the cold-L1 dependency
inventory, omitting RX/TX/fabric source dependencies. Receipt review caught the
incomplete closure. That receipt was rejected and retained separately; the
maintained script now validates/binds the full first-address dependency union
and reruns safety, covers and controls before publishing a result. The resulting
local command/read proofs each bind 72 inputs. No native RTL defect is claimed.

Queued-read induction also admitted a ghost consumed-cache state without the
native producer having published its result. The continuation now asserts the
native sticky producer-valid/EXEC relationship. Extending to wire release then
exposed a ghost second-command take before the synchronized ACK falling edge;
the phase relation is asserted rather than assumed. Earlier ERROR traces remain
ignored research evidence. Only complete safety/cover/control results are
accepted; these refinements do not establish later memory or recovery behavior.

### December 7 — Cold read-byte monitor state and open-drain checks

Unaccepted read-byte drafts required the internal output level to be high for
an open-drain one, although released OE and pulled-up SDA are the architectural
condition. Other induction failures constrained unused lane flag/pending bits
and inactive guard phase flags, and omitted the retained native producer/consumer
history after the old ACK endpoint. These are harness defects; no qualified RTL
change follows. The maintained monitor checks released OE/SDA, used flag bits,
active idle state, compiled registers and actual producer/release history.
The eight-bit FF wire oracle remains unchanged. The final source-bound proof,
independent decoder and three actual fault controls pass; rejected drafts and
traces remain ignored under build. See the first-read-byte report.

The first new full-timer checker unit-test fixture used the wrong LEVEL encoding.
The fixture now derives the expected 6144/4128 CTRL words from the specification.
All 12 checker tests and all 14 native timer cases pass; no native test oracle or
RTL was changed to fit a failure.

### December 7 — Directed lane test accounting and post-RET re-entry

The first action-field collector expected 3,072 cases, but its explicit Cartesian
product is 1,536. Every functional assertion passed; the case-count arithmetic
was corrected and both native runs repeated on the final source.

The first busy-CALL routine test kept CALL slots enabled through RET and sampled
one additional edge after RB cleared. A fresh CALL after RET is architecturally
legal, so that harness incorrectly included a new routine in the old busy-state
check. Competing CALLs now remain installed through the data operations and are
removed before RET. All busy-state exclusion checks remain, plus real urgent
fetch preemption/RIR retention, SRAM round-trip, GETK/LDIH and reset checks. Both
simulators pass. Neither failure established a qualified RTL defect.

### December 7 — Actual-L1 integration induction history (unaccepted research)

Replacing the proved cold boundary with native L1 exposed arbitrary induction
state: first an active routine before the first address, then an invalid later
RPC/data access. Neither is a reset-reachable hardware counterexample. Both
initial base checks pass and induction fails; witness export subsequently errors
with a solver sort mismatch. The runs are preserved, never accepted. The draft
adds native state/pipeline/register and compiled-routine bounds as assertions,
not favorable environment assumptions. Safety, native complete covers and real
fault controls must all pass before a new theorem can be accepted.

### December 7 — Confirmed RX EV_RESET/sample two-phase position bug

**Fixed in the Verilog** by `f26fb1bd`, which is in v1.1.0.

**Open against the qualified RTL.** P8/P38 require an event with EV_RESET to
restart word framing at phase0 before a concurrent sample enters it. In
`trw_pin_rx.v`, the sample branch updates word/count/taint from the reset base
but leaves stored `fph` unchanged. If the previous phase was phase1 and the
new first word is incomplete, the next sample uses the stale second length.

A legal synchronized-pin reproducer (`test_pin_event_phase_reset.py`) sets
LINKED_RX lengths2/1, rising events with no B qualification, and EV_RESET. Two
zero samples finish phase0; simultaneous data/clock rises then reset/sample a
one; the next one should publish DATA3 at clock46. Qualified RTL publishes
DATA0 at30 and EVENT at38 but misses DATA3. The initial test's unrelated lower
event-timestamp fixture was corrected by checking event polarity, with the
unchanged exact DATA payload/clock oracle. Baseline still fails on the missing
word. No qualified hardware change introduced this defect.

The default I2C program uses EV_QUAL=1, whose stable-B qualification excludes
this simultaneous linked-clock/event case. Existing accepted scoped theorems
retain their premises; this does not establish that every possible program is
unaffected. The general primitive violates the written contract and must be
resolved before freeze.

Isolated candidate patch: [persist the reset phase during sample](reports/patches/rx_event_phase_reset.patch),
adding `fph <= fph_b` in the sample branch. Qualified `src/` is unchanged. The
reproducer passes on both full/lean candidate Icarus builds. Candidate native RX
unbounded PDR framing bounds and both-order full-width covers pass; both
wrong-reset and length17 controls produce actual FAIL/VCD. Broader native pin
regression and independent Verilator validation are in progress. Adoption would
change a physical source and requires affected verification, source-bound
evidence and fresh physical qualification; the old GDS is not a fixed netlist.

### Linked TX loses the byte boundary edge on simultaneous acceptance

**Fixed in the Verilog** by `0e18feb6` (2026-12-16), which is in v1.1.0.

The native SPI flash READ probe at half period 40 reproduces a linked TX
handoff failure at the second data byte. The synchronized falling edge
and take of 0x705C coincide with rem=0 and lk_ret=1. The old shift takes
its return-to-idle path, while the new shift loads eight bits without
preloading or emitting the first bit. The subsequent controller sample
still sees one rather than the expected zero. P6/P9 require the next
word's first bit to replace the pending return to idle on that edge.
The 36-clock passing control takes the next word after the tail edge
and preloads normally. The correct byte reached the pin unit on both
runs, ruling out the SRAM payload for this failure.

An isolated candidate drives the accepted word directly at the coincident
edge and advances the bit index and remaining count. It preserves the
one-bit tail case explicitly. The directed SPI replay is running; broader
semantics, timing and qualification are pending. Production sources have
not been changed.

### December 20 — Warm I2C bounded endpoint was outside the AIG horizon

The first warm transaction evaluator stopped just before its deadline-triggered
registered assertion could be observed. A code review of the warm STOP fixture
exposed the issue because its terminal phase drives SCL low but an inherited
terminal assertion required SCL high. The short horizon had hidden that
contradiction. The checker now runs through reset and assertion-observation
overhead, independently counts elapsed clocks, and requires the terminal phase
after the intended deadline. The warm STOP endpoint checks SDA release in its
actual low phase. The corrected bounded runs cover this accounting error.

### December 21 — Pin coverage stopped at test discovery

Both pin jobs in Phase 4 functional run 50838755138 stopped before
simulation because their collector still expected 60 cases. The
configured test modules already discovered 92 cases. The refreshed
collector checks reviewed counts per module, rejects skips and expected
failures, and checks that all selected cases ran before accepting the
runtime bins. The updated full-unit suite passed 106 cases and the
final coverage check on Icarus and Verilator.

## Phase 5 annotated simulation tool failures

L8-SDF caught a Tiny Tapeout Icarus 13 VPI assertion at initialization of
the UART TX gate-level test with timing and interconnect annotation
enabled. The first failing diagnostic is a NULL handle passed to
`vpi_scan`. A reduced fixture reproduces the assertion on an escaped interconnect
instance name. An OSS CAD Suite
Icarus 14 attempt hit a separate bundled glibc and libpython mismatch.
The [replay report](reports/PHASE5_SDF_REPLAY.md) retains the source hashes,
flags and recovery attempts.

A warning-enabled annotation control also exposed a malformed SDF path in
the first aliased harness. Icarus skipped annotation and proceeded with
functional simulation. The corrected replay uses the checked absolute
path and enables SDF warnings.

## Submission firmware examples

### SD CMD0 lost response words when host reads were delayed

The first whole-chip CMD0 test received the first two words and lost the
last two while the host waited for the transaction to end. The initial
firmware forwarded each sample directly into the blocking host path,
which could keep the RX producer from releasing the next word. The
receive lane now buffers the four response words in registers before
publishing them. The same pin-level reproducer passes under Icarus and
Verilator. The model test exercises the case with a one-entry host queue.

### DHT11 response began before the programmed wait

The target routine issued a relative gap before anchoring the pin unit's
cursor after a long idle. With the old cursor, the first response mark
appeared about 1.4 µs after release. The routine now synchronizes the
cursor before the gap. The pin test checks the delay and all 40 bits.

### SD CMD8 dummy transmit word blocked the next request

An early CMD8 draft queued a 16-bit all-ones transmit word for eight
clocks after deselect. That left the MOSI shift engine partway through
the word and delayed the next command. The clock generator now emits
the eight deselected clocks while MOSI stays at its high idle level.
The model regression sends two requests with delayed drains of a
one-entry host queue and checks both wire transactions and replies.

### Draft burst readers saved zero instead of the SPI reply byte

The first ADXL345 and MAX31856 burst routines treated a reflex CALL's
source operand as a register argument. CALL dequeues the token but
does not copy its payload to r0. A separate MOV reflex now saves each
reply before CALL stores it to SRAM. The tests verify two transactions
with different reply orders and delayed reads from a one-entry host queue.

The IEC 62056-21 frame check also caught the missing even-parity bit on
the opening slash. The left-justified audio check caught a right-word
select pattern inherited from the I²S example. Both firmware constants
were corrected and the pin checks cover the affected fields.

### Unit CI rejected firmware routines without compiler-recognized bounds

The all-program compiler-report check in integration unit run #1462
stopped at the MAVLink heartbeat's backward conditional branch. Checking
all reports exposed ten more cases. The firmware now uses constant
countdown loops or forward-only branches. Modbus reply export keeps its
received-length termination inside a 256-iteration limit, and COBS
encoding uses bounded passes over the 32-byte buffer. The existing CI
requirement still checks every default program for a static bound.

### HOST_OUT poll can consume a token that SPI did not report

**Fixed in the Verilog** by `900aa40a` (2026-12-23), which is in v1.1.0. `test_internal/host` tests it.

A PYNQ-Z2 report identified a one-clock gap between the SPI read-data
snapshot and the host's availability sample. On the same RTL in main
and v1.0, an arrival in that gap can be consumed even when a burst
reported empty or a blind read shifted stale data. Icarus reproduced
one loss per sweep for both reads at SCK divisors 8, 16 and 32. The
board capture did not identify the precise cycle of its missing bytes.

The proposed aligned availability sample eliminated all six failures
in a scratch build. A separate status-then-data sweep on unmodified
RTL also passed at the three rates. Use serialized two-transaction
reads for a blocking HOST_OUT subscriber. A permanent regression and
hardware requalification are pending.

## TRIPWIRE IDE

### Sandbox trace lagged one sample when an open-drain pad was released

The trace combined the new output enable with the input level resolved
before the clock edge. A sandbox program that drives and then releases
`uio0` now checks that the pad level rises in the same sample that
`uio_oe0` falls. The IDE resolves the pad again after stepping, before
recording that sample.

### A stalled I²C experiment lost its waveform

The cycle limit raised an error before publishing the recorded trace.
The IDE now reports the timeout as a failed run with the partial trace
and checks attached. A regression cuts the clock budget short and
verifies the failure and VCD export.

### Invalid firmware arithmetic interrupted an IDE request

A divide by zero escaped the compiler's normal diagnostics. The IDE
returns a readable error, and compilation and simulation now run in a
separate time-limited process. The worker regression submits an invalid
constant and then runs a valid program successfully.

### The IDE worker depended on the caller's PYTHONPATH

Running IDE tests with pytest's configured import path still left the
worker without `tripide` on its Python search path. The launcher now
passes the checkout's tools directory explicitly. The existing worker
regression passes under plain `python -m pytest`.

## Pre-submission review of v1.1.0 (December 24)

We reviewed the released chip once more and compared it with the model on random programs
(`test_internal/l2/test_random_programs.py`). The hardware is frozen, so the chip bugs below stay in
v1.1.0. None of them changes what a shipped UART, SPI controller or I2C program does on the wire. Each one
has a workaround.

### Bugs in the released chip

On the branch `v1.2-asic` all 21 are fixed (D-216, D-218, D-222). It is not the submission. The workarounds are for v1.1.0.

| # | Block | What happens | Cause | Found by | Workaround and check |
|---|---|---|---|---|---|
| 157 | Lanes, host loading | A program loaded over one that has run can fail. A routine that was stopped halfway still owns the lane or the SRAM, and a halted store loop can overwrite the new program | Clearing RUN stops the lanes but does not reset their routine state | Review, then `test_internal/chip/test_program_switch.py` | Pulse `rst_n` before every load after the first. `Host.load()` now refuses a chip that has run. The switch test shows the failure without the reset and the pass with it |
| 158 | U0 bit sync, HDLC | A frame of exactly 2,048 bits (or a multiple) gets no end marker, and the next frame's bytes follow on, so the host gets one long frame that is marked good. With `CRC_SKIP` set, correct frames over 2,048 bits are reported as bad. Frames of 2,032 and 2,064 bits are fine | The committed-bit count is 11 bits and wraps to 0, which means "no frame" to the end-of-frame logic (`src/trw_pin_bs.v:204`, `:271`) | Review, on the pin unit | Do not send HDLC frames of a multiple of 256 bytes, FCS included |
| 159 | U0 pulse output | With PRESC = 1, the second level of the last bit of each word is one clock too long. P17 says that it is exact | The next word is taken one clock late (`src/trw_pin_tx.v:214`) | Review and, separately, the random programs | 20 ns. DShot leaves a gap behind each word anyway. `ws2812.trw` then has a low time of 50 clocks (1.00 us), which is the most that the data sheet allows. Its comment says that every bit gets the extra clock, but only the last bit of a word does. Set the times one clock shorter if every bit is a word |
| 160 | Pin receiver | `SETN rx` during a SHIFT_RX word does not go back to "wait for IDLE", as P37 asks. One wrong word can come first | The restart clears the bits but not the state (`src/trw_pin_rx.v:201`) | Review, on the pin unit | Send `SETN rx` while the line is idle. No shipped program does otherwise |
| 161 | U0 bit sync | The bit number in ERR `0x1nnn` (stuff error) and `0x2nnn` (abort) counts from 0 on the chip and from 1 in the model. P23 says only "line bit" | The spec does not say where the count starts. `PIN_UNIT_RTL.md` counts from 0 | Random programs | Treat the number as a hint. No shipped program uses it |
| 162 | U0 bit sync, DELIM = flag | After an idle line, the chip collects words from the first edge. The model waits for an opening flag | P27 does not cover noise before the first flag | Random programs | Noise on an idle line can give one short frame with a bad FCS. The CRC check rejects it |
| 163 | U0 bit sync | The edge that starts a frame does not clear "this bit was already resynchronised". The first bit of that frame then skips its resync, if the bit before it had one | The frame start sets the bit clock but leaves the flag (`src/trw_pin_bs.v:453`) | Random programs | One resync is skipped in a bit that was just aligned. No effect on the CAN, USB and HDLC tests |
| 164 | U0 bit sync | A received word or verdict is lost (with OVERRUN) if the previous one is still there. The model let it wait for one word time. P26 says "one status/output token may wait" | The chip has a waiting place for status events only | Random programs | Read words as they come, as for every other receiver (section 4.5) |
| 165 | Linked shift (SPI target) | A reply word that is taken in the one clock where chip select ends, while the last bit of the word before it is still ending, is kept but not put on the pin. This also needs a controller that breaks off in the last bit of a byte. The next reply then starts one bit late | A take has priority over the abort, and the preload is dropped (`src/trw_pin_tx.v:391`, `:431`) | Random programs, 6 of 168 on the two SPI target programs with fast random chip selects | Load the first byte of the next reply after the "chip select ended" event. The shipped SPI target programs do not guard this one clock |
| 166 | U0 bit sync | After a run of equal bits at the very end, one stuff bit is sent even if nothing follows. D-061 says that the line is released | The stuff decision does not look at the queue (`src/trw_pin_bs.v:320`) | Review, on the pin unit | Shipped CAN, HDLC and USB programs always send a CRC, a flag or an end of packet with its own rule |
| 167 | Channel fabric | A HOST_OUT port set as a tap can show an old tag with new data | A tap does not hold its sender, and the host reads tag and data in separate clocks | Review | Connect HOST_OUT as a blocking subscriber. All shipped programs do |
| 172 | Pin receiver | Two `SAMPLE` commands due in the same clock add one bit, and OVERRUN is not set. P38 allows one bit per clock and asks for OVERRUN | Both use the same one-bit request | Random programs, 1 of 670 | Leave at least one clock between two samples. All shipped programs do |
| 173 | `trw_pin_bs.v`, U0 `JAM` | A `JAM` with bit [0] set and bit [4] clear drives the line. P28 and D-063 say that the chip must ignore it | The decoder ignores only the bit, not the command. The RTL notes (P-G38) had the same wrong reading, and no RTL test sent the command | Random programs, seeds 9008033 and 9009013, HDLC settings | Open in the chip: the RTL is frozen. **Do not send `JAM` with [0] and without [4].** No shipped program does. The random test tells the model about it |
| 182 | U0 bit sync | A frame that the chip starts itself keeps the fraction of a clock at which its bit clock stood. P21 says that the bit clock is set to the clock in which our first bit starts. All bits of that frame can be up to one clock (20 ns) later than in the model, and the shift stays the same through the frame | Our own start does not set the bit clock, it only uses its next boundary (`src/trw_pin_bs.v:450`) | All programs on the Verilog (`scripts/programs_on_rtl.sh`), with USB, whose bit is 33.3 clocks | None needed: a USB low-speed bit is 667 ns. With a whole number of clocks per bit, as in CAN and HDLC, nothing changes |
| 185 | U0 bit sync | A `FRAME` n for the frame in progress that is taken in the very clock in which bit n is sampled is not used, and LATE is not set. The frame then ends without a verdict. P24 asks for one or the other | The LATE check sees the count before that bit (`src/trw_pin_bs.v:427`) | Proof of the bit-sync receiver (`scripts/formal_bitsync_rx_reference.py`) | The window is one clock (20 ns). Send `FRAME` at least one bit before its n. The CAN programs send it 15 or more bits before |
| 186 | U0 bit sync | A `FRAME` with [11] (for the next frame) that is taken in the very clock in which a frame starts is lost: neither this frame nor the next one uses it | The frame start clears the stored length in the same clock (`src/trw_pin_bs.v:591`, `:624`) | The same proof | The window is one clock (20 ns). `can.trw` is safe: its second lane sends the length of every frame again while the frame runs |
| 187 | U0 bit sync, DELIM = flag | With IDLE_BITS = STUFF_N + 2, the smallest value that P20 allows, an aborted frame ends without its ERR `0x2nnn` | The sample that makes the bus idle comes before the abort rule. P20 asks for the opposite order (`src/trw_pin_bs.v:229`) | The same proof | Set IDLE_BITS to STUFF_N + 3 or more. `hdlc.trw` uses 8, with STUFF_N = 5 |
| 188 | U0 bit sync, `JAM` | An armed JAM can be one bit too long. If the sample point is in the last clock of a bit, a second error can come in the very clock in which the JAM for the first error starts. The JAM then starts again one bit later. P28 says that it fires once | The error is stored although the JAM is no longer armed (`src/trw_pin_bs.v:496`) | Proof of the bit-sync sender (`scripts/formal_bitsync_tx_reference.py`) | Put SAMPLEOFS at least one clock before the end of the bit. Every shipped program does |
| 189 | Pin units, cursor | A cursor older than 32 767 ticks moves up to 32 767 ticks ago when the next `GAP`, `LEVEL`, `OE`, `SAMPLE` or `SETN` rx is taken, but it keeps its clocks inside the tick and its fraction. P32 wants a whole number of ticks. So the result is early by up to PRESC − 1 clocks | The tick counter stops at 32 767 while the clock counter `er` runs on (`src/trw_pin_tx.v:318`) | Writing the proof of the timed sender (`scripts/formal_pin_timed_tx_reference.py`) and a test of the same case on model and Verilog. Now `test_p32_a_very_old_cursor_moves_up_to_a_whole_tick`, run by `scripts/programs_on_rtl.sh` | It shows only if PRESC is 2 or more and the first commands after a pause of more than 32 767 ticks are at least eight long GAPs in a row. A `SYNC` or a late `LEVEL` first avoids it, and every shipped program does that |
| 190 | Pin units, CLKGEN with a `tap` connection | `CLK`, `GAP`, `CLK`: the pause is missing if the `GAP` is taken one clock before the last release of the first burst and the second `CLK` one clock later. The chip joins the two bursts, and the time of the `GAP` counts only for what follows them. The same holds for any other command between the two `CLK`s | P34 lets a `CLK` in the clock of the last release continue the burst. The chip does so even when another token was taken in between (`p_end && !(tx_take && h_ext)`, `src/trw_pin_tx.v:460`). In the model the second `CLK` waits for the `GAP` | Asking whether tokens can come in two clocks in a row, which the proof of the timed sender took for impossible. Now the `BUGS #190` part of `scripts/formal_pin_timed_tx_reference.py`, and `test_p34_a_gap_between_two_clk_tokens_counts` on model and Verilog | It needs tokens in two clocks in a row. Only a `tap` connection to a pin unit can bring them, or a connection that is moved in that very clock. Over a normal connection it cannot happen, proven by `scripts/formal_proof_conditions.py`. No shipped program connects a pin unit with `tap` |
| 210 | U0 bit sync, HDLC | A receiver hears nothing if the other side already sends flags without a pause when the chip starts, or when a setting is written. P27 does not say that the line must be idle first | The search for the first flag begins only after the bus was idle: a frame bit needs `in_frame`, which only a frame start at an idle bus sets | A review with fresh eyes, December 28, with the shipped `hdlc.trw` at the chip's pins | Start the chip first, or leave the line idle for IDLE_BITS bits once (8 in `hdlc.trw`). Fixed on the branch `v1.2-asic` (D-222) |

### Bugs in the model, tools and documents

| # | Where | Bug | Fix |
|---|---|---|---|
| 168 | `tripsim/bitsync.py` | A bit boundary or sample point between two clocks acted one clock late. The queue took a new word while a CRC or an end of packet was still waiting (P25). The bus counted as idle while we were still driving it. The next word was taken in the clock of the last bit, and the chip takes it one clock later. A JAM could start in the middle of a bit, at another node's frame start (P28). After a SYNC, queued bits could go out inside another node's frame (P21). The line-bit count did not restart at a flag (P27). The "refused" event came one clock late (P26) | Fixed. The CAN, USB, HDLC and Ethernet program tests still pass |
| 169 | `tripsim/lane.py` | The routine counter had 10 bits. The chip has 9, for 512 words | Fixed: the width comes from the spec file |
| 170 | `tripsim/pinunit.py` | Six small differences from the chip. (1) A chip select that ended in the clock after a preload left the preloaded bit on the pin (P15). (2) Pads with OE_AUTO started as driven (P29). (3) An open-drain pin ignored the OE command (P31). (4) A CLK burst did not begin with IDLE if a LEVEL had left the pin active (P11). (5) A word taken from idle in the clock of a TX_EDGE used that edge. The chip uses the next one. (6) After a deselect, the next word was taken one clock early | Fixed, all six found by the random programs. For 5 and 6 the spec is silent, and the model now follows the chip |
| 171 | Setup | The RTL compiles with Icarus 12 and Verilator 5.049, but not with Icarus 13 or Verilator 5.055, which reject a name used before its declaration | The RTL is frozen. `docs/DEVELOPMENT.md` now names the versions |
| 174 | `programs/espi_get_config.trw` | Each eSPI clock was 2.5 chip clocks at 50 MHz, so the periods were 40 and 60 ns in turn. At 20 MHz the specification asks for at least 50 ns. The test accepted both lengths and checked only the average | Fixed: the chip runs at 40 MHz and each period is 2 clocks. The test measures eight kinds of interval on the wire, and the old program fails it |
| 175 | `test_random_draw.py`, I3C | The test sent RSTDAA, which clears a device's address, and then expected an answer at that address. It did not check the slow open-drain phase | Fixed in the test: the device obeys the broadcast commands, and SCL must stay low for 200 ns where SDA is open drain. The program did not change |
| 176 | `test_ethernet_demo.py`, `receive_limit` | The test failed in Icarus when it ran alone. It reads the whole buffer, and a damaged frame can end early, so it read SRAM words that nobody had written | Fixed in the test: it clears the buffer first |
| 177 | `scripts/record_replays.py` | The time limit for one test stopped only the outer `make`. The simulator under it went on. One recording that could never end ran for 22 hours and wrote 2 GB | Fixed: each test runs in its own process group, and the time limit, Ctrl-C or closing the terminal stops the whole group |
| 178 | `fpga/pynq-z2/host_stream.v` | With UART, SPI and I²C at once on the FPGA, about 1 round in 70 lost an SPI byte, and the pin unit raised its flag. Our test host read the chip with SCK at clk/10 and could not empty HOST_OUT in time. The simulation ran only two rounds and missed it | Fixed in the test host: SCK is clk/8, the chip's limit. 141 of 141 board runs passed. The chip did not change |
| 179 | `tools/host/audio_sound.py` | Sound stalled at 24,414 samples per second on the FPGA board. The shipped `i2s` returns a word for every word it plays, and our FPGA host could not carry both directions. About a quarter of the returning words were lost, and the player counted them to know when to send more | The player stays at 16,276 samples per second, where the board plays for 60 s without a gap. A program that only plays, `i2s_play`, kept up at 24,414. At full volume its sound cut out in the headphones, although every sample was sent in time. We did not know the cause and removed it (2026-12-25). Two days later we found a fault in how we read WAV files that would explain it, see #195. The chip did not change |
| 180 | `tools/capture_replay.py` | A CI job failed before its first test: `HTTP Error 503: Backend.max_conn reached`. It happened five times on December 25 | The download of the pinned recordings was tried only once. Fixed: a busy server is tried again up to four times, 52 s in all. The SHA-256 check of every file stays. `test_capture_download.py` covers it |
| 181 | `tripsim/pinunit.py` | After a CLK burst, the model took the next word one clock after the last release. P3 allows it one clock before that release, and the chip does so. A chip select after a clock burst then came 2 clocks later in the model than on the chip | Fixed, with a test for three periods. Found by running all programs on the Verilog. The random programs had not met it: they rarely let a burst end with a word waiting |
| 183 | `tripsim/bitsync.py` | If a SYNC and the first data came within one bit while the bus was idle, the model started the frame at the second bit boundary. P21 says the first, and the chip does so | Fixed, with a test. Found with the CAN and USB programs on the Verilog |
| 184 | `tripsim/pinunit.py` | A SHIFT_RX that had received its one word (no AUTOREARM) stayed stopped in the model when pin C deselected the unit and selected it again. P15 says that it waits for IDLE again, and the chip does so | Fixed, with `test_p15_a_stopped_shift_rx_rearms_when_deselected`. Found by reading P15 for the proof of the receiver. No shipped program uses the two settings together |
| 191 | `sd_native_init.trw`, `rmii_tx.trw` | The compiler warned that a loop in each program has no limit on its time. Both loops always end, but one count was calculated from an address and the other loop counted upwards | Fixed before the programs reached `main`: the SD card program picks 3 or 9 words, and the RMII program counts down from 64. `test_reports_and_slot_budget` found it, and both chip tests pass again in Icarus and Verilator |
| 192 | `formal_i2c_prefix_composition.py` | `repo-audit` failed on the merge to `main`: one proof was stopped after its limit of 600 s. It had passed 22 of 24 runs in 27 to 88 s, and its input was the same, byte for byte | The solver gives each statement a slice of real time, so every run takes a different path. Fixed: the circuit is simplified first and the slices are off. The statements and the limit are the same. Five of five runs then took the same path, in 12.5 s, and the planted mistake is still found. The checker of the results expects exactly this setting for this proof, and the old one for all others |
| 193 | `test_cec.py` | The nightly job with lanes at half speed failed in `test_the_tv_wins_when_both_start` | A mistake of the test. It let the TV start after 7 bit times, but at half speed we start after 7.25. The TV was simply first, and we waited and then sent our message, as we should. Fixed: the test measures when we start, so both start together at either speed |
| 194 | `spi_i2s.trw` | With music over I²S and settings over SPI at once, a setting left silent samples in the music. HOST_IN holds one token. With an SPI byte between two samples, the second one needed two trips over our host link, about 30 µs, and a sample is due every 31 µs | Found in simulation, before the first run on the board. Fixed in the program: a ring in the SRAM holds 32 samples. The script also sends four samples behind each SPI byte. Our first test had missed it, because the model let the host's queue wait inside the chip. The test now copies the timing of the link, and the old program fails 8 of 9 cases |
| 195 | `tools/host/audio_sound.py` | A WAV file played with gaps: 2.75 s of sound, 2.75 s of silence, and so on. `read_wav` multiplied each sample number by 48,000 before it divided. NumPy on the board's 32-bit processor counts with 32 bits, so this overflowed after 2.75 s | Found in the recording of the first SPI demo on the board. The chip had sent every sample it got, but every other piece was silence. Fixed: the division comes first. Our PCs count with 64 bits, so no test had noticed. A new test counts with 32 bits, and the old code fails it |

### Found while making v1.2

#196 to #198, #200 and #211 are mistakes in our fixes. They were never in a released chip. #210, #217 and #219 are in v1.1.0 too. The others are
in the model, the tools, the tests or the documents.

| # | Where | What happened | Cause and fix |
|---|---|---|---|
| 196 | `trw_pin_rx.v`, model | After the fix of #160, a `SETN` rx that came while SHIFT_RX already waited for a word made it wait for the idle level again. A word that started in the next clock was lost. v1.1.0 receives it | The restart did not look at whether a word had begun. Now it does, in the chip and in the model, and P37 says so. Tests: `test_160_setn_rx_while_waiting_does_not_hide_the_next_start`, `test_setn_rx_while_waiting_does_not_hide_the_next_start` |
| 197 | `trw_pin_bs.v` | A unit that is switched off could set its OVERRUN flag | The queue from the fix of #164 counted the second and third report of a clock without asking whether the unit is live. Found by `scripts/formal_bitsync_tx_reference.py` |
| 198 | `trw_pin_bs.v` | With `FRAME` n = 0, each bit after the 2,047th ended the frame again | The bit counter from the fix of #158 stops at 2,047, and 2,047 + 1 is 0 in 11 bits. The comparison now has 12 bits. Found by `scripts/formal_bitsync_rx_reference.py` |
| 199 | `test_chip_tap_saturation.py` | The long functional tests of #38 failed in `chip_tap`, in both simulators | The test still set HOST_OUT to `tap`, which the fix of #167 took away (F8). It now checks that the bit reads 0, that all 258 tokens reach the host, and that a waiting token holds back the next. The eight other ports are tested as before. It fails on v1.1.0 |
| 200 | `trw_pin_bs.v` | After the clear without a reset (H2a), a received word of the old program could reach the next one. A word that waited in U0's bit-sync engine was loaded although the unit was inactive | The load did not ask whether the unit is live. Before H2a a unit could only become inactive by a reset, so it did not matter. The reference of the proof had the same gap, and the random programs never cleared the chip. It needs a host that writes the ports before the pin settings; `load_sequence` does it the other way round. Found by reading every changed line. Tests: `waiting_word_does_not_reach_the_next_program`, a planted mistake in `scripts/formal_bitsync_tx_reference.py`, and random programs with `RANDOM_CLEAR=1` |
| 201 | Model | A `SAMPLE` in the middle of a SHIFT_RX word moved the regular samples behind it by one bit | The model counted the bits of the word, not its own samples. The chip follows P5, which now says so. Found by random programs, seed 33014. Test: `test_p5_sample_bits_do_not_move_the_samples_of_shift_rx` |
| 202 | Model, P34 | The chip takes a `CLK` that fills the burst counter to 511 half a period earlier than the model | P34 did not say when a period leaves the count. It is the start of its ACTIVE half, as in the chip and the proof. Found by random programs, seed 12006187. Test: `test_p34_a_period_leaves_the_count_when_its_active_half_starts` |
| 203 | `tools/host`, H2a | After the clear without a reset, the SPI controller could return 0x52 instead of 0xA5: every word was shifted by one bit | During the load the output pads still belonged to the old program. If one of them changed after the new receiver had its settings, and the receiver uses it as its clock, it counted a bit. After a reset all output pads are 0, so it cannot happen there. The random programs did not show it, because their test writes one setting of each unit again right before RUN, and that restarts the receiver. Found by proving that a cleared chip acts like a fresh one (`scripts/formal_clear.py`). The clear now releases all pads first (D-220), no chip change. Tests: `pads_of_the_old_program_are_not_received`, a planted mistake in `scripts/formal_clear.py` |
| 204 | Model, P28 | With NRZI, the model sent the level of a `JAM` as a data bit. The chip drives the level itself | P28 says "drives the level", and P29 codes only data bits, so the chip is right, and its proof says the same. The text now says so plainly. No shipped program uses `JAM` with NRZI. Found by random programs, seed 88003006. Test: `test_p28_jam_drives_the_line_level_also_with_nrzi` |
| 205 | Model, P21, P29 | An SE0 without bits at bus idle. After a `SYNC` the model waited for ever, the chip sends the SE0 at the next bit start. And the model took the echo of the SE0 as the start of its own frame, the chip takes it as an edge of another node | The document did not say. It now says what the chip and its proof do: only bits from the queue wait for the bus and start a frame. No shipped program sends such an SE0. Found by random programs, seed 88008023. Tests: `test_p29_se0_without_bits_does_not_wait_for_the_sync`, `test_p21_the_echo_of_an_se0_starts_no_frame_of_ours` |
| 206 | `tools/host` | A load that was broken off, or one without a RUN, left its settings behind. In the next program, #157 and #203 could come back: the SPI controller returned 0x52 instead of 0xA5 | `load()` cleared the chip only if RUN bit 15 was set, and in these cases it is not. It now always clears first. A load with a reset, as on the PYNQ board, was never affected. Found by a reviewer. Tests: `load_after_a_load_without_a_run` and `load_after_a_load_that_was_broken_off` in `test_program_switch.py` |
| 207 | `tools/host`, H1 | With the SPI controller changed to mode 3, every received word was shifted by one bit, also after a reset | The owners bring the output pads to their idle levels. A receiver that already listened to the clock pad counted this rise as a bit. The load now writes the first setting of each unit once more after the owners, which restarts it. No shipped program was affected. Found by a reviewer. Test: `spi_mode_3_after_a_reset` |
| 208 | `tools/host`, H1a | A program without a lane loaded without an error and never did anything | The pin units work only after a RUN. The load now runs an empty lane 0 for such a program, as D-041 had asked for. Found by a reviewer. Test: `a_program_without_lanes_works` |
| 209 | `tripc`, ISA §4.4 | An endless delay loop: a slot that writes f0 in every clock, and another slot that waits for f0. The second one never fires | The document said that a slot waits exactly one clock for a flag. That holds for one write; if the flag is written in every clock, it is always pending (L9). The text now says so, and `tripc` warns. No shipped program does this. Found by a reviewer. Test: `test_warns_about_a_flag_that_is_always_pending` |
| 210 | `trw_pin_bs.v`, P27 | An HDLC receiver stays deaf if the other side already sends flags without a pause when the chip starts. `programs/hdlc.trw` then receives nothing. v1.1.0 has the same fault | The search for the first flag began only after the line had been idle. Now it begins at once (D-222). The document asked for a flag after bus idle, so the proof did not see it. Found by a reviewer. Work-around for v1.1.0: start the chip first, or leave the line idle for IDLE_BITS bits (8 in `hdlc.trw`) once. Tests: `test_210_flags_from_before_the_start` (from each bit of a flag) and `test_hdlc_fill.py`, both fail without the fix |
| 211 | `trw_pin_bs.v`, P24, P27 | DELIM = flag with a `FRAME` n that is shorter than the frame: all later frames are lost until the line is idle. v1.1.0 does not have this fault, our fixes of #158 to #166 brought it in | After bit n the stuffing rule stopped, and without it no flag is found. With DELIM = flag it goes on now (D-222). No shipped program uses `FRAME` with flags. Found by a reviewer. Test: `test_211_the_next_frame_after_frame_n` |
| 212 | Model, P5, P13 | Bits that `SAMPLE` took before the start edge of a SHIFT_RX word: the model dropped them, the chip keeps them in front of the word | P13 collects all bits in one word, and only a restart clears it. The proof of the receiver says the same. P5 now says so too. No shipped program does this. Found by random programs, seed 89003009. Test: `test_p13_sample_bits_before_the_start_edge_stay_in_the_word` |
| 213 | Model, P18 | A `SAMPLE` and a `SETN` rx due in the same clock: the model kept the bit if the `SAMPLE` command came second. The chip drops it, as P18 says | The model went through the two in the order of the commands. Found by a reviewer. Test: `test_p18_a_sample_in_the_clock_of_setn_rx_is_dropped` |
| 214 | Model, P27 | `FRAME` for the next frame with DELIM = flag: the model used the length for the first flag only if the line had been idle before | It took the length at the frame start, not at the flag. Found while testing #211. Test: `test_p27_flags_from_before_the_start` |
| 215 | Model, P29 | An SE0 behind a waiting `SYNC` did not go out during a frame of another node. P29 says that it does not wait, and the chip follows that | The model took a `SYNC` from its queue only when no frame was running, and stopped there. Found by random programs (seed 91006003). Test: `test_se0_goes_out_in_a_foreign_frame_although_syncs_wait` |
| 216 | Recordings, Verilator | One recording for the FPGA board, `random.clear_89005`, has one wrong clock while a program is loaded. The board differs there, and it is right | The latches of the pin settings open at the clock edge at which `sel_q` stores its value. Verilator let the new setting through first. Icarus, with the latches as well, agrees with the board. The random recordings now come from the chip with flip-flops for the settings (`scripts/random_replays.sh`). Found on the board. The finished gates show the same in Verilator, in the same clock, and in Icarus they agree with the board |
| 217 | `programs/can.trw`, P26 | Two CAN frames wait, and the last EOF bit of the first is disturbed: the second never goes out, and the program waits forever. In v1.1.0 as well | The `SYNC` of the second frame is taken when the last bit starts. The error in this bit then clears it, as P26 says. The program no longer checks this bit, because all receivers have accepted the frame by then. Test: `test_a_disturbed_end_does_not_stop_the_next_frame` |
| 218 | Model, P25 | Stuffing switched on inside a run that is long enough already: the model put in a stuff bit, the chip does not | P25 did not say it, and now follows the chip. Its receiver counts in the same way. Test: `test_stuffing_switched_on_inside_a_run` |
| 219 | `programs/ps2_host.trw` | If the chip starts while the keyboard is sending a byte, or a clock is lost or added, all later bytes are wrong, until the host sends something. In v1.1.0 as well | The program counted 11 falls of the clock for each byte and never looked for the pause between two bytes. Now the free second lane starts the count again after 150 us without a clock. The host's request holds the clock low for 200 us and not 110 us, so that the count is right for it too. Found by asking of every program what #210 taught us. Tests: `test_start_inside_a_byte`, `test_lost_or_extra_clocks` |
| 220 | P25, model | With STUFF_N = 15, stuffing switched on inside a run of 15 or more equal bits: the chip puts a stuff bit after the next equal bit. P25 said that there is none, and the model did that | The chip counts runs up to 15, so each further bit looks like the 15th. The proof's second sender counts the same way, so it did not see the difference to the text. P25 now says it, and the model follows (D-224). No protocol that we know needs this. Found by a reviewer of the documents. Test: `test_runs_are_counted_up_to_15` |
