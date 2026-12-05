# Conditional UART no-overrun acceptance

The default 115200-baud `uart.trw` receive-only configuration passes the
source-bound acceptance review. This accepts the UART no-overrun subproperty;
the combined L5b phase exit item stays open for I2C and SPI. The separate new
8E1 firmware is outside this proof's scope.

The [review receipt](phase4_uart_accepted.json) combines unbounded native-RTL
lemmas with a [finite full-chip wire witness](phase4_uart_wire_witness.json):

- Native RX completion spacing and startup quiet time.
- The actual compiled receive lane, full fabric and registered HOST_OUT consumer.
- The native RX/producer overrun contract.
- All 256 payload values at the default baud, contiguous 8N1 frames, four bad stop
  bits, DATA/ERR checks, zero native status flags and independent sigrok decoding.
- The host-drain premise checked at each of the 256 native RX completions.

The theorem requires the host to consume each previous reply before the next
completion, no HOST_IN/TX traffic, a continuously selected receiver and fixed
configuration. It is not an unconditional host-throughput, analog/metastability
or universal wire-data-decoding proof. Finite wire witnesses demonstrate that
legal frames and the proof premises are exercised on the full chip.

The acceptance checker rejects mismatched pin images, stale/conflicting sources,
weaker startup guarantees, incomplete or skipped wire tests, missing negative
witnesses and missing decoder results. Eleven tests exercise those checks.

Review found the old cadence lemma stated two quiet startup clocks while the
full-fabric service initializes through boot 3. The receiver already needs many
more clocks to complete a frame; no chip failure was observed. The native lemma
now explicitly proves three quiet clocks, and composition/acceptance check that
this guarantee covers the service startup premise. The entire chain passes again.

The first local wire run could not initialize sigrok's libusb library inside the
sandbox and returned empty decoder output. It was correctly rejected. A complete
rerun with offline decoder access passes; no missing decoder result was waived.

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_uart_rx_program.py
# Run test_uart_acceptance with TRIPWIRE_UART_ACCEPTANCE_RESULT pointing to
# build/phase4-uart-acceptance.json and matching XML there.
python scripts/ci/phase4_uart_acceptance.py
```

The maintained formal workflow prepares the native proof chain, full-chip witness
and acceptance check together. New CI success is required after publication.
