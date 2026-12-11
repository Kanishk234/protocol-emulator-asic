# Native cold L1 versus the wire proof boundary

Cloud [48828449246](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48828449246)
at `3533ecb5` passes unbounded PDR18.170s, both native completion covers9.642s,
and actual wrong-boundary-word/blocked-take FAIL/VCD4.779/4.427s.

The actual compiled L1 and one-clock read-only SRAM retain the existing
first-advance graph and oracle. The comparison producer boundary is extracted
from the accepted native wire/owner generator. Its later responses choose zero,
an admissible behavior of that boundary's overapproximation. Assertions compare
native and boundary input takes, output load/valid/sequence and active O0
payload forever under cold CTRL3009/read-direction, no later input, arbitrary
publication gaps and monotone output release. Actual cache advance returns
within40 clocks under four-clock grants. No equality is assumed.

Independent source/log/config/status/snapshot/control review and native witness
decoding verify both actual input takes, two-clock first response timing,
seven ordered one-clock SRAM returns and pointer1/cacheFF/M_WAIT/PC304.
Observed direction-to-return time is31 clocks in both covers. Release alternatives
are checked at the actual cover endpoint after the observed return, rather than
at an earlier first-complete clock. Boundary-only wires unused by the cover may
be optimized away; their equality is established by the unbounded proof and
fault controls, not invented waveform observations.

[Proof receipt](phase4_i2c_memory_refinement.json) and
[independent review](phase4_i2c_memory_refinement_review.json) retain exact scope.
This is a supplied cold-token interface refinement, not complete native-wire
composition. A new broader-context check in formal_i2c_cold_interface.py covers
arbitrary unavailable heads, actual grant/time phase and actual wire CTRL/read
spacing/absent I0 input before checked cut mapping. Later controller ACK/NACK,
warm/repeated/write/recovery behavior and whole L5b remain open. Both aggregate
compiler flags remain false and no Phase4 gate is newly complete.
