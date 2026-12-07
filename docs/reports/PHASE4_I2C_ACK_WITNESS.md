# Finite native first-address ACK wire witnesses

Three fixed-schedule traces now connect the compiled target's actual L0 and L1,
full fabric, U0 RX/TX, guard and digital open-drain feedback through the first
address ACK. An independent decoder checks the real wire samples and native
command/release signals. This is finite existential evidence, not an accepted
unbounded ACK or whole-target proof. Phase 4 remains 3/9.

| Wire address | Ninth sampled SDA | Native U0 TX words | RX publications |
|---|---:|---|---:|
| `0xA0` | 0 (ACK) | DATA `0x0000` | 2 |
| `0xA1` | 0 (ACK) | DATA `0x0000`, then DATA `0x70FF` | 2 |
| `0x00` | 1 (NACK) | None | 3 |

The read's second word is the cached initial byte with its eight-bit length
field. Each trace has exactly one START, eight decoded address bits and one ACK
sample. The decoder checks minimum four-clock SCL phases, ACK setup before the
ninth rise, held SDA during the ninth high phase, subsequent release, actual
consumer sequence acknowledgement/producer release, and absence of a published
own ACK for matching addresses. Nonmatching SDA never drives low. The third
publication in the nonmatching trace is the sampled NACK bit.

The [source-bound receipt](phase4_i2c_ack_witness.json) binds all accepted-prefix
inputs, current ACK generator/decoder, regenerated native source/hex inputs,
cover log and three VCD hashes. All three strengthened covers reach step 140.
Raw outputs remain ignored under `build/formal_i2c_first_ack_wire_witness/`.
The checker has 11 tests, including wrong ACK, command corruption, missing
producer release, own-ACK publication, incomplete clocks/endpoint, unknown
observations and a driver-only VCD missing native signals.

The SRAM boundary uses the exact 304 compiled words with documented one-clock
read latency and held output. Assertions require every read within those loaded
words and prohibit writes before the endpoint. Unloaded SRAM is not fabricated
as initialized. This is a synchronous interface model, not a new macro/formal
or routed-timing qualification. Guard feedback is direct; the pad-owner mux is
not instantiated. No host writes, resets or reconfiguration occur after boot.

Earlier draft covers depended only on the driver endpoint; cone inspection
showed they did not witness native ACK behavior. They were rejected. Maintained
covers require decoded bus address/ACK, command consumption and a sticky native
wire monitor, with explicit kept observations. Independent decoding is required
after cover generation; assertions are not checked by cover mode itself.

The draft also reused a three-clock age helper after extending the final data
high phase to thirteen clocks. A real clock-119 counterexample caught this;
the exact new driver's corrected saturation-at-twelve relationship passes an
independent local PDR check. The old trace is retained in ignored build output.
The nine-clock ACK availability oracle and wire assertions were not relaxed.

Actual-L1 bounded/symbolic safety attempts hit the unchanged 180-second budget
and are unaccepted. The first cold cached-reply lemma is now separately proved;
composition work using that boundary remains open. Later data reads, queued
responses, SRAM writes, repeated transactions and recovery are not established
by these three traces. No compiler-composition flag or exit item is promoted.

Recheck existing local evidence in the project venv:

```sh
PYTHONPATH=scripts/ci python scripts/ci/phase4_i2c_ack_witness.py
```

To regenerate the three strengthened covers, call `generate` from
`scripts/formal_i2c_first_ack.py` into a fresh directory, then run its
`proof.sby reachable` task with the pinned formal CAD Suite. The prototype's
safety CLI intentionally produces no accepted theorem receipt.
