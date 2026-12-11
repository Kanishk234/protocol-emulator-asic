# Phase 4 `tripc` and formal-proof reconciliation

**Formal run:** [48462937586](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48462937586)  
**Reviewed:** 2026-12-10  
**Scope:** compare the compiler's current reports for the default UART and SPI
programs with the accepted UART and SPI proof results. This is an evidence
comparison, not a new proof or a Phase 4 gate closure.

## Results

| Program / proof | Compiler report result | Formal result | Interpretation |
|---|---|---|---|
| `programs/uart.trw` | Fresh `tripc` report SHA-256 `eca5cbde77675c6a18dc1c0401467617982415c8d8284601a85b9beda5a39430`; L0 service is explicitly **unclassified** because its slots are conditional/multiple/non-forwarding. | Run 48462937586 marks `uart_l5b_accepted: true`: native no-overrun safety plus a finite full-chip 256-payload wire witness. | Consistent, not contradictory: the proof's six-clock bound is conditional on its explicit receive-only, fixed-configuration, no-HOST_IN and host-drain premises. It does not convert `tripc`'s general L0 service into an unconditional bound. |
| `programs/spi_target.trw` | Fresh report SHA-256 `0b06e26a18789fb3c6b86dabe48e0ee2c7e7e966cc5dabda3e9dc149d0804475`. | In the same run, the embedded report exactly matches the fresh `tripc` output for the one-word program proof, two-word burst proof and repeated-transaction proof. | Compiler inputs and proof receipts agree for all three variants. Each theorem retains its stated selection, readiness, sampling and transaction-spacing premises; these component passes do not close aggregate L5b. |

## Evidence limits

- The UART result is not a proof for arbitrary host stalls, echo, TX, every UART
  mode, analog pad behavior or metastability.
- The SPI results do not establish unrestricted arbitration or partial-byte
  abort service. Their documented premises still apply.
- The overall compiler-premise audit in run 48462937586 reports
  `phase4_gate_complete: false`. In particular, I2C command availability needs
  9 clocks while the original proved window is 8; the wider 9-clock case has
  coverage but unproven entry premises. `native_wire_rx_composed` and
  `later_transaction_memory_composed` are also false.
- Therefore this reconciliation closes neither the aggregate L5b item nor any
  Phase 4 exit checklist item. Phase 4 remains 3/9.

## Reproduction

With the project virtual environment active, regenerate compiler reports using
`tripc.compiler.compile_file()` for `programs/uart.trw` and
`programs/spi_target.trw`, then compare their report text and SHA-256 against
the values above. The SPI workflow comparison checks exact embedded report
text for all three SPI proof variants. Formal artifacts are retained by the
linked workflow run; ignored local copies are not required for the source
repository.
