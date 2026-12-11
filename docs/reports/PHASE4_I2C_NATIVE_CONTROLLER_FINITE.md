# Actual native-L1 controller-wire witnesses

Cloud48873578923 at7c58fcb4 passes both covers92.847s, the fixed-schedule
250-clock diagnostic and real controls. Independent cover review decodes
START/addressA1/ACK/first FF byte/controller ACK0 or NACK1, actual RX/L0/fabric
packet order, owner mux, seven ordered native SRAM returns and real L1 state.
The routine has returned before controller take; actual ACK enters M_ADVANCE6,
NACK enters M_IDLE0, pointer1/cacheFF/RPC304 and no extra write are observed.
[Finite review](phase4_i2c_native_controller_finite_48873578923.json) checks all
recorded source bytes against the exact historical Git revision, and raw
status/config/log/snapshot/VCD hashes. It does not relabel old evidence current.

Unbounded induction ERROR478s is not accepted. Its invented write-direction
history starts native L1 in a read routine, later halted with buffered RIR.
Added asserted write-prefix M_PTR/initial registers/no routine activity and
matching-address history. Earlier wire/data/endpoints stay asserted; no new
assumption or hardware change. Fresh integration48892549926 is queued/running.
[Failed induction](phase4_i2c_native_controller_induction_48873578923.json).
The service-window extension separately needs its corrected START-history proof.
These are finite integration witnesses, not a completed native/wire theorem,
second wire byte, warm/write/recovery composition or whole L5b acceptance.
