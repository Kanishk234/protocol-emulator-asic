# Phase 4 I2C native service interface

The native checkout starts at `0a8192f5311020712ace45a5d1524e9c5378bfb9`. All 601 entries in `L5B_BUNDLE_MANIFEST.json` matched after extraction. The firmware is `programs/i2c_target_eeprom_guard.trw` (SHA-256 `de605e839863f6115c821cd344e06bb66e7334812c5f15a4ae9c77ef4ac36613`). Each linked receipt binds its sources and available generated inputs. The lane-only harnesses stub SRAM with a registered read return and use the compiled slot, register and constant images.

| Trigger and endpoint | Clocks and spacing | Entry and environment | Exit and evidence |
| --- | --- | --- | --- |
| `memory_load[0]` to `released[6]` | The first post-publication sample is age 0. The limit of age 7 permits up to 8 rising-edge intervals from the load edge. | Initialized read at the fixture address. Compiled L0/L1, native fabric and guard. L1 gets SRAM at `tnow[1:0]==1` and the read return is registered. Fixed 65/60, 37/13 and 25/25 timings, plus 0–3 added clocks in each controller response phase of the offset fixture. These are finite schedules. Both loads are observed in a running native schedule. A replacement load requires the older reply to be released. | Valid while outstanding, one release on NACK, two on ACK. Release means producer reuse is permitted and valid may remain asserted. [Bounded offset receipt](phase4_i2c_read_reply_pause_offsets.json) and [fixed 400 kHz receipt](phase4_i2c_read_reply_service_65_60.json). |
| `age==direction`, DATA 1 with `memory_take==2'b10`, to `age==direction+32` | 32 edge intervals. CTRL precedes direction by 4 clocks. ACK/NACK arrives 32–48 clocks after direction. | Compiled L1 initial image, all four delimiter offsets relative to the one-in-four grant, one-clock SRAM return, release mask held at `2'b11`. The fixture initializes the current byte to FF and SRAM address 33 to A5. | First reply DATA FF by direction+2. By direction+32 state 7, clear busy flag, pointer 1 and cached A5 through the response edge. ACK publishes DATA A5 by response+2. NACK changes state to idle without another publication. [Bounded proof and four covers](phase4_i2c_warm_prefetch.json), [quiescent entry](phase4_i2c_l1_idle_entry.json), and [inductive retention with no input](phase4_i2c_l1_idle_retention.json). |
| Compiled L1 direction take to successor readiness | 32 edge intervals. CTRL is four clocks earlier. | Arbitrary coherent initial pointer and cached byte, all four grant phases, registered one-clock SRAM return. Reply output is free at entry and may remain occupied until direction+10. No other input through the response. | DATA for the current pointer by direction+2. Exactly one LD of SRAM word `32 + ((pointer+1) & 255)`, no write, and the matching cache and full state-7 idle predicate by direction+32. [Bounded proof and covers](phase4_i2c_native_cache_address.json). |
| Controller ACK/NACK take to next reply or idle | 2 edge intervals in the symbolic-data proof, with response at direction+32. | State 7, cache for the successor pointer, output reusable, and DATA 0 (ACK) or DATA 1 (NACK). The fixed-data prefetch receipt also spans response offsets 32–48. | ACK publishes the symbolic successor byte. NACK enters state 0 without toggling the reply sequence. [Bounded proof and covers](phase4_i2c_native_cache_address.json), [fixed-data timing sweep](phase4_i2c_warm_prefetch.json). |
| Warm two-write STOP sequence to post-STOP idle, then any input-free idle interval | STOP follows the fixture's final write token by a symbolic 4–7 clocks. Retention is unbounded after entry. | Arbitrary written bytes, four independent grant phases, one-clock SRAM returns and the fixture's output release premise. | State 0 with inactive execution, pending and reservation state. Architectural registers remain stable, with no SRAM access or reply publication throughout the idle interval. [Bounded entry and inductive retention](phase4_i2c_post_stop_retention.json). |

The wire side must establish the L0 receive state and subscriber cursor independently of cache readiness. With matching scopes, publication by direction+2 and release within eight edge intervals put first-reply producer reuse by direction+10. The symbolic cache proof explicitly allows occupancy through that bound, so the first release need not be assumed to prove first-byte readiness. The wire side still supplies the legal delimiter, direction and response token sequence, including the earliest response time and absence of conflicting input during pauses. The inductive state-7 receipt covers an input-free interval from the now-checked idle predicate. A general arbitrary-pause composition still needs legal resume and L0 delivery on the corresponding schedules.

## Transaction composition

The [audited recovery matrix](phase4_i2c_wire_receipt_audit.json) covers partial addresses and writes at one through seven received bits for STOP and repeated START across the three fixed profiles. The proof progress report identifies the separate cold partial-read STOP partitions and a warm bit-seven STOP case. Their coverage does not establish a uniform post-delimiter entry state with a queued reply or pending SRAM operation. The two-write [all-grant-phase proof](phase4_i2c_warm_write_grants_all_offsets.json) checks wrap and readback for symbolic bytes, pointer reload and ACK/NACK on the supplied schedule. The retention theorem gives later START a stable register state after quiescence. The transition from the actual delimiter fan-out and partial RX state to that quiescent entry remains open, particularly for an immediate repeated START and an outstanding reply.

Fresh compilation with `tripc.compiler.compile_file` and `tripc.response.analyze_queries` using `programs/analysis/i2c_memory_response.json` reports 4 clocks for L0 address ACK and 2 for L0 data-write ACK. Those queries run from eligibility to response visibility. The 8-edge producer-reuse and 32-edge prefetch windows have different endpoints. The compiler queries contain neither window.

## Reproduction

Use the isolated checkout with the verified bundle extracted at its root. Run the memory-capped jobs sequentially.

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
export PYTHONPATH=tools
python scripts/formal_i2c_native_reply_delivery.py
python scripts/formal_i2c_native_reply_delivery.py --fault
python scripts/formal_i2c_warm_prefetch.py
```

The first two commands use the bundled AIG offset fixture. The monitor compares tag and payload at the actual L0 `lane_take[1]`, checks sequence and token stability until release, and requires the take to precede the release. L1 publishes DATA with a zero high byte. The 0x70 command prefix is added by L0 only after consumption. The fault control changes the expected first byte from FF to FE. Raw results and solver output stay under `build/i2c-native-reply-delivery`.

L5b remains unchecked pending native and wire composition on the same sources and required formal CI evidence.

The new [native reply receipt](phase4_i2c_native_reply_delivery.json) passes 42 properties over 1,492 frames for all 8,192 held parameter assignments. Both reply paths share the same token stability, L0 ownership and producer-reuse assertions. The contents differ by path. The first reply is FF, controller ACK enables the symbolic successor reply, and controller NACK exits with only the first reply released. Existing [pause endpoint witnesses](phase4_i2c_read_reply_pause_witnesses.json) exercise ACK and NACK. The deliberate FF-to-FE expectation change produces a definite violation at frame 461 in every member of the first 64-assignment group. This is a monitor fault control. The first checker run incorrectly expected L0's 0x70 command prefix on the raw L1 token and failed at the same take. The monitor now checks the raw L1 token.

The [component delimiter receipt](phase4_i2c_delimiter_service.json) proves L1's same-EVAL CTRL take under routine activity and output backpressure. The [bounded readback guard receipt](phase4_i2c_readback_guard_delivery.json) connects five L0 CTRL publications to both L1 and guard takes in the first post-load sample and to producer release in the following sample. Its guard premise measures a 20-clock gap after START and a 6-clock gap after STOP. The [STOP spacing receipt](phase4_i2c_stop_spacing.json) checks at least 13 clocks from accepted write DATA to STOP in its wire-RX fixture. That spacing must still be transported through L0 and multicast before it can discharge the L1 STOP-entry premise.

Regenerate the linked compiler budgets and compiled image with the following command.

```sh
mkdir -p build/i2c-native-tripc
python -m tripc programs/i2c_target_eeprom_guard.trw \
  --response-queries programs/analysis/i2c_memory_response.json \
  --linked-budget programs/analysis/i2c_memory_linked_budget.json \
  --response-results build/i2c-native-tripc/results.json \
  -o build/i2c-native-tripc/image.json -r build/i2c-native-tripc/report.md
```

The image SHA-256 is `ba8efc73ab0998dc836e914195deac74a8e11cef3a948b267cba5a4d2afad403`. The response results SHA-256 is `dd36f1d003b3a93125c341890f748d89791ac55d95c558682cba4b1d4a689e5c`. The linked budgets conditionally predict address/data arming in 8/6 clocks, with target-low setup of 61 clocks at 400 kHz and 21 at 1 MHz. Those figures inherit the eligible-EVAL, free-producers and idle linked-TX premises.

`tripc` also predicts up to 31 clocks for `advance_read` from CALL EVAL through RET observation. The 32-clock native prefetch receipt starts at the earlier direction-token take and ends at the cache and lane-state assertions. Both use one slot per four clocks. The different event pairs keep the compiler number from serving as a substitute for the native check.

The fresh recovery audit reproduces the bundled receipt byte for byte (SHA-256 `3224c69432cfcb792cd98852a82772db3671d149dc1521cb96d50e246f74fee0`). Run `python scripts/ci/phase4_i2c_wire_receipt_audit.py` to repeat the 42 address, 42 partial-write and 21 partial-read STOP partition checks.

## Connected warm readback boundary

Run `python scripts/formal_i2c_native_readback_entry.py` against the verified 65/60 snapshot. The [bounded composition receipt](phase4_i2c_native_readback_entry.json) passes 49 properties over 8,794 frames for all 256 written bytes. At the first STOP bus-idle interval, L1 is in state 0 with no routine, pipeline, reservation or pending operation, pointer 0x20 and cache FF. The delimiter and reply producers are reusable. After pointer reload and repeated START, the real DATA 1 direction take sees state 1, a quiescent pipeline, pointer 0x27, the cached written byte and free reply output. The later DATA 1 NACK sees state 7, pointer 0x28, cache FF and the previous reply released. Terminal STOP returns to quiescent state 0 with the pointer and cache preserved. The input phase distinguishes direction and NACK even though both are DATA 1. Icarus reproduced the initial monitor failure caused by counting NACK as a second direction token.

This covers the compiled warm sequence at 400 kHz. A queued reply surviving into a legal delimiter, arbitrary partial-read recovery, and earlier STOP with pending SRAM outside that schedule still require composition. The bounded matrix and inductive retention give separate prerequisites for those transitions.

## Symbolic SRAM cache partitions

The four 55-frame SMT safety partitions pass with `tnow[1:0]==1` as the L1 grant and all four direction offsets. The compiled entry table and routine words are retained. Only the selected current and successor data words are symbolic. Initial pointer and cache are loaded through the halted lane interface, so this is a contract from coherent entry. The connected warm receipt establishes one such entry through the actual compiled bus path.

Each partition reaches ACK, NACK and an ACK witness with FF-to-00 pointer wrap and maximum first-reply occupancy. Wrap witnesses reach steps 50–53 as the grant offset changes. The monitor distinguishes the routine's data LD from its CALL table fetch and instruction fetches. The exploratory monitor that counted CALL table fetch as data LD was corrected after its VCD showed address 2 as the routine entry word.

```sh
for offset in 0 1 2 3; do
    python scripts/formal_i2c_native_cache_address.py "$offset" || break
done
```

The cache runner validates the generated parent inputs against `phase4_i2c_warm_reply.json` and invokes the bundled parent generator if the warm native snapshot is absent. Its source-bound receipts include the four elaborated input sets and cover witness hashes.

## L5b continuation

The warm readback boundary now passes at 65/60, 37/13 and 25/25 clocks. Both 1 MHz cases vary the initial idle by 0–3 clocks, enumerating every SRAM rotation phase and written byte for 1,024 assignments each over 3,619 frames. The same 49 native and pad properties hold in each profile. The 400 kHz case retains its original cadence and 256 payload assignments. Run `python scripts/formal_i2c_native_readback_entry.py 37`, `25` or `65` to reproduce the corresponding receipt. [37/13](phase4_i2c_native_readback_entry_37_13.json), [25/25](phase4_i2c_native_readback_entry_25_25.json), [65/60](phase4_i2c_native_readback_entry.json).

The response-pause closure still has two distinct solver limits. The existing partitioned join reports a possible violation of property 11 with a zero definite-violation mask. Adding native cursor, reply and pipeline state to the partition key still yields a possible violation. Retaining separate cubes reaches the 10,000-state budget after forgetting only the same upper timestamp bits. These experiments give no RTL counterexample and no arbitrary-pause acceptance.

Formal CI [run 49947863480](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49947863480) matches the bundle base. The extracted repeated SPI artifact has all 57 source hashes matching that revision, with passing safety and covers and all four expected failures. It retains the whole-byte CS and HOST service premises. UART native stages passed in that artifact, but the workflow skipped its later decoder and wire-acceptance step after the Phase 4 program job failed. The cold-read cover passed and its waveform decodes. The base's review rejects the stale owner dependency hashes for `trw_pin_io.v`, `trw_pin_rx.v` and `trw_pin_tx.v`. The first-address prerequisite also rejects the base's stale `trw_pin_tx.v` binding. Both checks accept the exact dependency updates supplied by the verified bundle. A new CI result is required for acceptance.

## Warm partial-read STOP recovery

The native transaction fixture now interrupts the warm read after any of its first seven bits. At the chosen bit the target must release SDA so that the controller can generate a STOP with SCL high. After the STOP and bus-free interval, a fresh START and write address receive the expected ACK. At the end of the post-STOP interval the reply producer is reusable, both STOP subscribers have taken the delimiter and L1 is quiescent with pointer 0x28 and cache FF. The initial write remains the only SRAM write. Every previous read bit is checked against the written byte.

Each profile passes 48 properties for 8,192 parameter assignments over 10,044 frames at 65/60 and 4,119 frames at both 1 MHz schedules. The parameters cover four starting SRAM phases, every prefix length from one through seven and every byte with the selected STOP bit high. The eighth prefix encoding repeats the seventh and the written bit at the interruption point is forced high, so multiple assignments can represent the same interrupted byte. The schedule after STOP is fixed and the next address is the shipped matching write address. The results leave variable pauses, repeated START during a partial read, other recovery addresses and earlier delimiters with a still-queued reply outside this scope. [65/60](phase4_i2c_native_warm_stop_65_60.json), [37/13](phase4_i2c_native_warm_stop_37_13.json), [25/25](phase4_i2c_native_warm_stop_25_25.json).

Run `python scripts/formal_i2c_native_readback_entry.py 37 --warm-stop` and repeat for `25` and `65`. The normal full-byte checks use the same commands without `--warm-stop`.

## Arbitrary holds on the initialized read

The [closed reachable-set receipt](phase4_i2c_native_reply_pause_closure.json) passes 45 properties for all 512 payload/response assignments at each of 65/60, 37/13 and 25/25. The controller may hold indefinitely at every phase boundary after meeting the fixture's minimum duration. The proof checks legal high-SCL SDA transitions, ACK setup and hold, the first byte, controller NACK exit or ACK and all eight bits of the symbolic next byte. The actual L0 take sees the intact L1 reply. The added assertion strengthens the publication-to-reuse bound to **seven edge intervals from `memory_load[0]`** in these initialized-read fixtures. The original age-7 bounded result still has the eight-interval convention described above.

The reduction preserves the native TX cursor's negative values and uses zero as the representative for nonnegative values. The SAT miter extracts the RTL's cursor arithmetic and proves equal late, due and underflow decisions and equivalent successors under zero token delay. The composed fixtures assert zero token delay rather than assume it. A one-delay scratch control makes the miter fail at a positive elapsed count of 0x3fff. The AIG checker also forgets the upper simulation time and the projected RX timestamp, retaining all four SRAM grant phases and keeping controller histories in separate abstract states. The 400 kHz run required 13,473 abstract states for the ACK assignment groups and passed with a 25,000-state budget within the memory cap.

```sh
for low in 65 37 25; do
    python scripts/formal_i2c_zero_delay_cursor.py --all-pauses --low "$low" || break
done
```

Safety holds even for a permanent controller pause. Completion requires the controller to resume. The existing bounded witnesses provide completed ACK and NACK schedules. The initialized-read fixture ends after NACK on the first byte or after transmission of the second byte and does not establish arbitrary transaction recovery or unlimited read continuation.

## Arbitrary holds across the warm transaction

The [warm closure receipt](phase4_i2c_native_warm_pause_closure.json) passes 57 properties for all 256 written bytes at each profile. Holds may last arbitrarily long at each controller phase boundary from the first START through final STOP. The sequence writes the end-of-page byte, issues STOP, reloads the pointer in a fresh transaction, issues repeated START, reads the written byte, sends NACK, then issues STOP. The proof checks every address and byte ACK in the sequence, legal SDA transitions while SCL is high, every warm data bit and the final idle state.

At all five CTRL publications the guard is ready and both subscribers take the intact token. The fabric then releases the delimiter producer. At both actual L1 STOP takes the routine/pipeline is already quiescent and the reply producer is reusable. This discharges the pending-operation and queue premises for this waveform family, including arbitrary longer phases. It does not transfer the result to every earlier delimiter or every order of transactions.

```sh
for low in 65 37 25; do
    python scripts/formal_i2c_native_readback_entry.py "$low"
    python scripts/formal_i2c_native_warm_pause.py "$low" --all-phases
done
```

## Formal CI and remaining acceptance

Formal run 50695237008 passed all eight jobs at `8420221a`. The downloaded default UART acceptance, I2C compiler-premise audit, and three cold-read wire reviews regenerated byte for byte. All 57 repeated-SPI source hashes and every listed log and VCD hash matched, and freshly compiled SPI pins and report matched the artifact. This accepts the default receive-only UART under registered host drain and the default SPI whole-byte sample proof under its declared HOST_IN setup and tail/gap premises. The existing workflow does not run the new warm and pause closure runners. [Source-bound CI verification](phase4_l5b_formal_ci_8420221a.json), [formal run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50695237008).

The unresolved scope is arbitrary legal I2C transaction ordering and recovery, including cases that reach a delimiter with a reply or SRAM operation still outstanding. The warm theorem discharges those entry conditions for its family. The separate recovery partitions cover their listed partial-byte schedules. A combined proof must establish the same entry invariants for the remaining legal paths and include the new proofs in accepted formal CI evidence. Keep L5b unchecked on that basis.

A separate bounded SPI recovery proof covers a mode-0 abort on the falling edge after each of the first seven samples, five clocks of CS-high, and a fresh byte with eight clocks of HOST_IN setup. In 104 steps it checks correct MISO samples for arbitrary old and new bytes, no overrun and exactly one RX DATA publication across abort and retry. Seven endpoint witnesses pass. This leaves the one-clock CS counterexample and arbitrary faster host schedules outside acceptance. [SPI partial recovery receipt](phase4_spi_partial_recovery.json).

The bounded readback monitor separately counts elapsed clocks and checks that its terminal condition is reached after reset and assertion-observation overhead. The warm STOP endpoint checks SDA release while SCL remains low at the end of the next address ACK. [Checker accounting correction](../BUGS.md).

## Recovery while an SRAM store is pending

The [pending-store receipt](phase4_i2c_native_pending_store.json) passes all four grant phases over 123 frames each for arbitrary initial pointers, write bytes and successor bytes. With L1 initially in an idle `M_WRITE` state, it takes the write DATA and then either STOP followed by START or a direct repeated START. In each partition, the reachability checks show both delimiter paths arriving with the store busy. Both paths preserve the committed write exactly once, the page-wrapped pointer and its cache. The next direction take sees `M_DIR` with an idle pipeline and returns the correct byte two clocks later.

The first delimiter is offered 5–16 rising-edge intervals after the write take. A subsequent START follows STOP by 1–8 intervals. The read direction is taken 65 intervals after START. The local age counter starts at zero on the first post-take sample. This is a native component result with a one-clock SRAM return and a free reply producer, so legal pin traffic must still establish those token premises or enter through the separately proved quiescent STOP case.

```sh
for grant in 0 1 2 3; do
    python scripts/formal_i2c_native_pending_store.py "$grant" || break
done
```

The warm proof additionally checks that the reply already has been released at the first read sample. The 37/13 repeated warm closure passes 59 properties across an arbitrary number of rounds with alternating symbolic payload and complement, persistent SRAM and lane state, fixed write cadence, and arbitrary read holds. An original-TX replay reaches three rounds with A5, 5A and A5. Run `python scripts/formal_i2c_native_warm_repeat.py` after the 37/13 warm closure. [Repeated warm receipt](phase4_i2c_native_warm_repeat.json).

The 115200-baud 8E1 image also passes native receive cadence and compiled full-fabric service under registered host drain, with DATA, parity ERR and host-stall covers. [8E1 receipt](phase4_uart_even_parity_service.json).

## Warm recovery through a fresh address

The [37/13 recovery closure](phase4_i2c_native_recovery_pause_37_13.json) passes 65 properties for 4,096 assignments. At the warm partial-read STOP the first reply has already been taken. During the bus-free interval, both lanes are quiescent, the SRAM pointer/cache are coherent, both prior outputs are released, and the receive frame, RX override and active TX shifter state are cleared. After the subsequent START the compiled target ACKs A0 and A1 and rejects representative nonmatch A2. The next direction cannot arrive before the eighth address sample. The seven preceding minimum bit periods already exceed the 65-edge recovery wait used by the native pending-store proof. The controller may hold arbitrarily from the preceding repeated START through the recovery address.

Run `python scripts/formal_i2c_native_recovery_pause.py 37` after the bounded warm STOP runner at the same timing. The direction check includes the last address high phase because a native take can occur there before the ninth-clock low phase. The existing full-address recovery matrix and this warm result use different entry scopes. They do not yet give an arbitrary-address warm recovery theorem.

The [25/25 recovery closure](phase4_i2c_native_recovery_pause_25_25.json) passes the same 65 properties for 4,096 assignments. It uses the corresponding balanced 1 MHz minimum phases and checks the same L0, L1 and pin framing conditions.

The [65/60 recovery closure](phase4_i2c_native_recovery_pause_65_60.json) passes the same 65 properties for 4,096 assignments. Warm partial-read STOP recovery with arbitrary holds from the preceding repeated START is now covered at 400 kHz and both 1 MHz timings for the defined matching and representative nonmatching addresses.

## Steady-state native read iteration

The [read-step receipt](phase4_i2c_native_cache_cycle.json) checks the repeated controller ACK path directly from coherent, idle `M_WAIT`. The reply producer can retain arbitrary prior valid and sequence bits, provided it is reusable. Across all four SRAM phases, the current byte is published in two clocks, the next pointer wraps at 0xFF, and L1 returns to idle `M_WAIT` with its successor cached by clock 32. The proof admits delayed producer reuse and checks the next ACK and NACK with twelve reachability covers. Together with the idle-retention lemma, this supplies the native recurrence for longer reads. Wire composition still has to establish that each response reaches L1 with that ready state and that each emitted reply is taken before the next incompatible event.

Run `python scripts/formal_i2c_native_cache_cycle.py 0` through offsets 1, 2 and 3 after preparing the corresponding symbolic cache-address partitions.

The [37/13 direct repeated-START closure](phase4_i2c_native_recovery_restart_37_13.json) also passes 65 properties for 4,096 assignments. It replaces the warm partial-read STOP and fresh START with a single direct repeated START wherever the target releases SDA. Both compiled lanes enter their address/direction states with the prior reply reusable, partial RX framing cleared, active TX shift aborted, and SRAM cache preserved. The following matching read/write addresses ACK, and representative A2 stays unacknowledged. Run `python scripts/formal_i2c_native_recovery_restart.py` after the 37/13 STOP recovery proof.

The [all-address L0 re-entry proof](phase4_i2c_native_address_reentry.json) passes unbounded PDR from idle with arbitrary retained flags and arbitrary already-released output valid, sequence and token storage. An actual producer presents START followed by any of the 256 addresses after an arbitrary hold of at least four clocks. On a match L0 publishes ACK within the compiler's four-clock eligible-DATA bound and forwards the correct direction. A mismatch produces neither. The covers exercise matching write, matching read and a rejected address. This establishes the native decision once the recovered wire supplies a correctly framed token and ready subscribers. Run `python scripts/formal_i2c_native_address_reentry.py`.

## Native handoff closure

The bounded [store drain](phase4_i2c_native_store_settle.json) passes for all grant phases and any allowed placement of the first STOP/START from five clocks after the write take. It establishes the exact predicate of the [unbounded store retention proof](phase4_i2c_native_store_retention.json) at clock 64. This includes the case where a delimiter reflex is in execution. The previous store commits once, and further CTRL-only waits preserve all registers and cause no SRAM operation or reply. The original monolithic arbitrary-wait attempt timed out. The two accepted checks connect at the shared native predicate.

Direct warm partial-read START recovery passes the same 65 properties for 4,096 assignments at each clock profile. The path enters address/direction state with queues and partial framing clear and the cache preserved. [65/60](phase4_i2c_native_recovery_restart_65_60.json), [37/13](phase4_i2c_native_recovery_restart_37_13.json), [25/25](phase4_i2c_native_recovery_restart_25_25.json).

The native deliverables are ready under the [wire integration contract](PHASE4_I2C_NATIVE_WIRE_INTERFACE.md). The acceptance decision for L5b depends on the wire proof establishing those premises for its legal input domain and the combined evidence on the same revision.
