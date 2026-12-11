# Controller ACK/NACK wire delivery

Cloud [48871205442](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48871205442)
at `020d3f4b` passes unbounded SMT k-induction27s, both covers70s and actual
wrong-forwarded-bit/blocked-memory-take FAIL controls101s/105s. Independent
review accepts raw configuration/status/log/source/witness bindings and actual
wire/owner/native RX/L0/fabric decoding. Both ACK0 and NACK1 reach memory I1
in5 clocks in the covers; unbounded safety requires at most20 clocks.

The graph retains compiled L0, native synchronized U0 RX/TX, guard, full fabric
and pad owners. It includes addressA1, address ACK and first FF byte before the
controller response. Controller SDA may change during its legal low tail;
all prior data/drive/sample assertions remain. The cold L1 boundary takes
immediately and supplies only the first cached reply through this endpoint.
This is not yet the actual native-L1 controller-response composition.

[Solver receipt](phase4_i2c_controller_response.json) and
[independent review](phase4_i2c_controller_response_review.json) record acceptance.
The aggregate was recovered locally from the three exact matching completed
cloud stages using `--assemble`; no solver was rerun and diagnostic BMC is not
used as unbounded acceptance. Stage origins retain actual run/revision; recovery
checks exact regenerated sources/configurations and successful induction logs.
Earlier ERROR/timeouts remain separate failed receipts, not erased history.

Native first-NACK completion is independently accepted separately. The next
integration checks use actual compiled L1/SRAM and establish the service-window
cut premises on this extended controller schedule. Later data, warm/repeated/
write/recovery and full compiler comparison remain outside the accepted scope.
No Phase4 exit gate ticked; whole compiler flags remain false.
