# Restricted correspondence for the RX fix

Two module-level proofs establish when the old qualified ordinary RX and D-205's
fixed RX produce identical load, tag, data and overrun outputs after common reset:

| Profile | Configuration and input premises |
|---|---|
| `no_reset` | EV_RESET=0; any ordinary RX mode, lengths/order/other settings; SAMPLE may be arbitrary |
| `linked_qualified` | LINKED_RX, event qualified by stable B=0 or B=1, SAMPLE=0; any lengths/order/other settings |

Both profiles allow arbitrary shared configuration changes outside the fixed
profile fields, and arbitrary shared pins,
restart/live/echo/SETN/free inputs. Scalar pin inputs are overapproximated; this
is not a legal-wire waveform or analog proof. No memory contents or program
behavior are assumed equivalent merely because these module checks pass.

Unbounded ABC PDR and DATA/EVENT covers pass in both profiles. Each relaxed
context produces an actual BMC FAIL/VCD: permitting event reset in the first
profile or removing stable-B qualification in the second exposes the old/fixed
difference. The proof deliberately does not assert universal equivalence.
See the [source-bound receipt](phase4_rx_event_context.json).

The reference is read from immutable commit `5f61c59e`, checked against official
receipt 47246278170. Header encodings must match that reference. The current RX
must be exactly the reviewed one-assignment fix. A rerun removes an old result
before starting; mismatching source, ERROR, timeout or absent fault witnesses
cannot create an acceptance receipt.

These are useful interface lemmas for reviewing old evidence. For example,
EV_RESET=0 is relevant to ordinary UART/SPI contexts; stable-B LINKED_RX is
relevant to the guarded I2C image. Every proposed use must establish the actual
profile premises, including constant configuration and absence of SAMPLE in
the second profile. The latter is not established for an arbitrary TX stream.
Existing I2C parent guards remain strict. No old proof hash has been relabeled
and no whole-program proof is transferred automatically.

Reproduce from the fix checkout with the project venv and OSS CAD Suite:

```sh
git fetch --no-tags --depth=1 origin 5f61c59e7eb225abf0c637795000d8c8a79e72cc
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_rx_event_context.py
```

The fetch is needed for shallow clones; a full clone already contains the
reference. The separate project formal job runs the same command and uploads
the generated miter, source copies, logs and witnesses. No official workflow,
physical setting or acceptance gate changes.

## Default UART/SPI carry-forward review

[The carry-forward receipt](phase4_rx_program_carry.json) retains the old accepted
UART 115200/8N1 receive/no-overrun and default mode-0 SPI target sample-validity
scopes. Every compiled pin image in both programs has EV_RESET=0. Every parent
dependency except ordinary RX matches its old digest; that RX is exactly the
proved historical-to-fixed substitution. After the original common receiver
initialization, identical RX interface traces in the unchanged surrounding RTL
preserve the original conditional observable properties.

This is proof composition through an explicit equivalence lemma, not a claim
that the old proof was executed again on the new source. All original host,
selection, timing, setup/gap and complete-byte premises remain. No arbitrary
reprogramming/partial-transfer recovery, extra baud/mode/parity configuration,
physical qualification or I2C completion follows. Original receipts are unchanged.

Run `python scripts/ci/phase4_rx_program_carry.py` after regenerating the bridge.
The checker rejects another changed dependency, enabled event reset, incomplete
images, bounded/missing proof, missing covers or absent actual relaxed controls.
Its eleven acceptance/rejection unit tests pass. The separate formal job checks
the bridge and carry-forward together.
