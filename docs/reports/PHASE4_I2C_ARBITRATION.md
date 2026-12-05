# I2C write-side arbitration prototype

`programs/i2c_controller_arbitration.trw` adds a separate write-side example on
the qualified hardware. It uses one lane, all 12 reflex slots, two existing pin
units and 135 SRAM words, including the entry table. It adds no RTL or dedicated
protocol primitive. The original controller image retains reads, repeated START
and its existing tests.

The prototype uses LEVEL, WAIT and SAMPLE commands. It changes SDA while SCL
is low, releases SCL, waits for the observed rising edge and samples SDA. A
mismatch returns ERR 1 and stops issuing data or clocks. After the winner's
STOP, a timed release holds the bus free before a queued START may execute.
This follows the write-side loss behavior in [NXP UM10204](https://www.nxp.com/docs/en/user-guide/UM10204.pdf).

The host must wait for each byte's reply before queuing another byte:

| Host token | Operation or reply |
|---|---|
| EVENT 0 | START; while waiting after loss, remains queued until recovery |
| DATA byte | Write eight bits and sample ACK/NACK |
| EVENT 0x8000 | STOP when the bus is owned |
| DATA reply | ACK=0 or NACK=1 |
| ERR 1 reply | Lost arbitration; let the winner finish before restarting |

The [progress receipt](phase4_i2c_arbitration_progress.json) binds 16 model
cases and 17/17 checks under each RTL simulator. At PERIOD=500 and 124, a rival
wins at each of the eight data-bit positions. Tests check the error reply,
released chip outputs through completion of the winning byte, a real STOP,
bus-free time of at least PERIOD clocks, and a queued START followed by a clean
address/write/STOP without reset or reload. The independent target receives 0x5A;
sigrok decodes that recovery write in every RTL case. Native counts include a
final completeness/source-hash check. These are two tested timing settings,
not a universal clock-rate claim.

Qualified-netlist replay is running separately and is not yet accepted. The
wider coverage gate stays open. This image does not implement reads or repeated
START, does not claim arbitrary multi-controller clock synchronization, and is
not a replacement for the original controller's complete feature set. No
physical timing, silicon interoperability or general progress theorem is implied.

The draft exposed a bus-free timing error: adding GAP to a stale cursor did not
wait from the winner's STOP, and SYNC after GAP cancelled the future cursor.
Recovery now re-anchors first and uses a timed released level plus output
handshakes to wait for completion. Model and RTL assertions measure the actual
STOP-to-START interval. The rival also completes the remaining data and ACK
clocks before STOP, avoiding malformed partial-byte decoder fixtures.
