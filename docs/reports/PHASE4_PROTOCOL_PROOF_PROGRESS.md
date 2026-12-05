# Program proof progress

These are conditional local lemmas on unchanged native RTL. They add proof of
specific firmware behavior; none is a whole-protocol or whole-chip proof.
The L5b exit item remains open.

| Check | Local result | What remains outside this lemma |
|---|---|---|
| SPI compiled lane payload service | Unbounded PDR and reachable covers pass; a host payload reaches DATA output within three clocks of visible input with at most one competing EVENT | Native host/fabric delivery, CS timing, sustained multi-byte composition |
| I2C compiled lane address handling | Unbounded PDR and covers pass; address-state entry, A0/A1 ACK and other addresses NACK | Establishing entry state from the wire, native RX/guard and memory service |
| I2C compiled lane write ACK | Unbounded PDR and covers pass; a valid address prefix reaches transfer state and subsequent data receives ACK within two clocks | General transaction timing, read path, recovery and sustained memory service |
| SPI native MISO transmitter | Unbounded PDR and covers pass; all eight bits checked at external rising sample edges, including A5/5A covers | Composition with payload delivery, other SPI modes, actual pads/analog timing |

The [program-service receipt](phase4_protocol_service.json) binds compiled
images, compiler dependencies, RTL and proof inputs. It uses ready output sinks
and explicit lane-state/prefix premises, not a physical host implementation.
The [SPI sample receipt](phase4_spi_sample.json) uses the shipped default
transmitter image, a preloaded MSB-first byte and continuously selected unit.
First sample is at least eight clocks after initialization; clock high/low are
each at least two clocks. A deliberately wrong transmitted bit is rejected by
a concrete counterexample. Clock assumptions are digital aligned edges, not
an analog timing margin claim.

The [I2C transmitter proof](PHASE4_I2C_ACK_HOLD.md) independently checks both
specified setup/hold profiles. Linking its command-arrival premise to actual
RX, program, guard and memory behavior is still required. Adding the RX and lane
bounds informally is insufficient without proving their composition premises.

The compiler reports remain conservative. These conditional formal bounds do
not replace an unclassified compiler result with an unconditional guarantee.

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_protocol_service.py
python scripts/formal_spi_sample.py
```


All three compiled-service harnesses now also reject a deliberately wrong
response image with a concrete SMT trace. SPI clears one length-field bit in
its scratch constant image; I2C changes only the relevant ACK instruction's
immediate to one in a scratch slot image. Native images remain unchanged.
Positive PDR and reachable covers pass again before each control runs. The
write prefix state is taken from the compiled XFER state, not a duplicated
numeric state encoding. These controls check the output-value assertions;
they do not discharge the remaining wire-level composition obligations.


Further [native composition work](PHASE4_PROTOCOL_COMPOSITION.md) now connects
SPI lane output to the real TX consumer, and I2C START processing to the real
multicast guard and both lanes for a fixed prefix. A separate native L1 lemma
proves immediate delimiter consumption despite routine activity/backpressure.
The [UART conditional subproperty](PHASE4_UART_ACCEPTANCE.md) is accepted under
its stated premises. These results leave the remaining SPI/I2C transaction
composition obligations explicit.
