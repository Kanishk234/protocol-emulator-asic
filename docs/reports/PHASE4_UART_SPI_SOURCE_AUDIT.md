# Fresh UART/SPI proof-source and compiler audit

[Formal49044166729](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49044166729)
on77788e1d passes the maintained UART chain,256-frame full-chip wire/decoder
witness/acceptance, and repeated SPI transaction proof with both covers and
all four actual semantic fault counterexamples. The
[source audit](phase4_uart_spi_source_audit_49044166729.json) checks all declared
current sources against fresh artifacts, strict physical qualification, compiled
pin/slot/register/constants and SPI compiler report. It reads actual task
configs/native snapshots/logs/statuses and VCD hashes; a status file or summary
without real successful solver output is rejected. No local solver rerun.

UART remains the default115200-baud receive-only8N1 no-overrun theorem with
fixed configuration, normal initialization, no HOST_IN/TX and host draining
each previous reply before the next completion. Three quiet startup clocks
cover native service initialization. The compiler still leaves general lane
service unclassified; the conditional formal six-clock bound adds explicit
premises, not an unconditional compiler-throughput promise. Separate8E1 is
outside this theorem.

SPI remains mode0/eight-bit/rise sampling with native RX contention, actual
compiled L0/native TX, two-flop pads and owner mux. HOST_OUT is always drained;
HOST_IN setup is at least eight internal clocks, SCK phases at least two, tail
and interbyte gaps at least five. Safety keeps symbolic payloads/pauses/whole-
byte boundary choices; only covers use fixed schedules. Unrestricted fast-CS
abort still gives a real fault witness, not unrestricted protocol conformance
or a new hardware change. Maximum-rate matrix reconciliation remains separate.

The UART/SPI conditional source/image/compiler review is complete for this
qualified checkpoint. A changed implementation/image/premise needs affected
review. Complete/general I2C, its timing/compiler composition, wider coverage
and freeze acceptance remain open. Phase4 stays3/9.
