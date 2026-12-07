# Cold I2C read through native pad ownership

December 7, 2026. Local accepted conditional evidence; Phase 4 stays **3/9**.

The accepted [cold first-byte graph](PHASE4_I2C_FIRST_READ_BYTE.md) now routes
SDA and internal guard feedback through the actual four-unit `trw_pins` mux.
The compiled owner map is programmed before execution: pad 16 belongs to U0,
pad 15 to U1. Other units' pin selectors, outputs and enables remain symbolic,
including selections of the owned pads. Native owner flops and A-before-N
selection determine the observed output. Only a read-only owner observation
port is added to the ignored formal copy; qualified RTL remains unchanged.

[Proof receipt](phase4_i2c_read_pad_owners.json) binds all 79 sources/dependencies.
[Independent wire/mux review](phase4_i2c_read_pad_owners_wire_review.json) validates
completed task configurations/snapshots/status/log/VCD hashes, decodes the full
read and checks actual owner/output/enable/feedback observations at every active
cover clock.

- Unbounded k-induction safety PASS: **46.519 s**. Address, admissible pauses and
  other-unit drive/selectors remain symbolic.
- Complete read A1 cover PASS: **89.261 s**, step **204**. This one cover uses the
  fixed admissible schedule; parent evidence separately covers write/nonmatch.
- Deliberately assigning the SDA pad to U2 produces actual **FAIL/VCD**, **20.478 s**.
- Independent decoding confirms A1, ACK=0, all eight FF bits, data-tail release,
  the actual DATA0/DATA70FF commands and no publication of own transmitted data.
  Every active sample has the exact owner map and correctly routed SDA/guard.

This closes the pad-mux connection for this cold-prefix/first-byte theorem.
It does not cover dynamic owner reconfiguration, arbitrary later SRAM data,
controller ACK/NACK, subsequent bytes, queued/warm/repeated transactions or
recovery. The proved cold-L1 interface reduction, static configuration, no reset
and timing premises remain those of the parent theorem: START hold >=40,
SCL high/low >=4 and final address high >=13 internal clocks. Both full compiler
composition flags remain false; whole I2C and L5b remain open.

Raw evidence stays ignored under `build/formal_i2c_read_pad_owners/`. Reproduce
with the formal workflow's pinned OSS CAD Suite:

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_i2c_read_pad_owners.py
python scripts/ci/phase4_i2c_owner_witness.py
```

Eight checker tests reject wrong owners, broken output/enable/feedback routes,
unknown values and incomplete native observations. The separate formal workflow
runs these cold I2C proofs as five independent matrix jobs, each retaining the
30-minute limit and complete artifact upload. No check was removed. Publication
and fresh remote CI for local additions remain outstanding.
