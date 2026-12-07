# Finite native L1 cold-read wire witness

December 7, 2026. This is a source-bound **finite cover/wire witness**, not an
accepted unbounded native-L1 theorem or a completed L5b gate. Phase 4 stays 3/9.

The graph uses actual compiled L0 and L1, native RX/TX, full fabric, guard and
four-unit pad owners. There is no cold-L1 interface reduction in this witness.
The SRAM interface supplies exact compiled initial contents with one-clock reads.
This cold read requires no writes; the native write-enable and sticky no-write
history are retained in the cover cone and independently checked throughout.

The complete fixed admissible A1 read reaches step 204. Independent wire decoding
checks START/address, ACK=0, all eight FF bits, tail release, actual commands,
producer releases and own-read suppression. Independent native mux checks confirm
SDA/guard owner routing. Native L1 executes `advance_read`, loads the next cache
value from SRAM and returns to M_WAIT with pointer=1, cache=FF, RB=0 and RPC=304.

The exact native SRAM access/one-clock-return sequence is:

| Address | Returned word | Role |
| --- | --- | --- |
| 2 | 299 | advance_read entry |
| 299 | 0841 hex | Increment pointer |
| 300 | 88FF hex | Load mask |
| 301 | 1802 hex | Mask pointer |
| 302 | C420 hex | Load next cached byte |
| 33 | 00FF hex | MEMORY[1] data |
| 303 | F100 hex | Return |

[Compact wire/memory receipt](phase4_i2c_native_read_wire_review.json) binds
all sources, completed cover status/log/config/snapshots/VCD and decoder. Ten
checker tests reject wrong addresses/returns, writes and unfinished pointer,
cache, state, busy, RPC or RIR endpoints. Raw evidence remains ignored under
`build/formal_i2c_native_read/`. Reproducing the source generation verified every
completed native snapshot/configuration before reusing the finished cover; no
completed solver task was unnecessarily repeated.

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
PYTHONPATH=scripts:tools python scripts/ci/phase4_i2c_native_read_witness.py --run-cover
```

Use the formal workflow's pinned OSS CAD Suite. The separate formal workflow
reproduces this explicitly finite task and uploads its evidence. Fresh remote CI
for the local additions remains pending.

The symbolic native-L1 draft remains research. Three earlier attempts passed
32-step base checks but failed induction, followed by witness-export sort errors.
Their induction traces include unreachable native history and values inconsistent
with the literal compiled ROM. The separate `formal_i2c_native_read_logic.py`
variant tests combinational literal-ROM lowering (`proc -norom`), preserving
functional behavior and all assertions. Its status must be checked independently;
this finite receipt cannot promote any safety result.

Static configuration/timing and the initial FF image remain explicit. This
witness ends before controller ACK/NACK. Later bytes, writes, queued responses,
warm/repeated transactions and recovery remain open. Both full compiler
composition flags remain false.
