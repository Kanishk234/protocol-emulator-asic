# Optional compact host session (experimental; not enabled by default)

The delivered default top still has ENABLE_AUTONOMOUS=0. That configuration
has the ordinary register map/pins and ignores these experimental addresses.
A separately elaborated ENABLE_AUTONOMOUS=1 chip initially speaks the same
legacy SPI protocol. Only an exclusive, trusted owner may load the exact
uart_rolling_capture profile and establish its +160/+161/+162 metadata.

Before capture admission, owner quiesces its source for bind; independently
read SRAM committed, released and epoch; one legacy write starting at 0x00f0
stores epoch/committed/released, followed by a separate one-word write to 0x00f3
(0x4c53 cold first 15; 0x4c54 warm first 24). Optional separate 0x00f4/read-ticket and 0x00f5/ACK-ticket writes before ARM default to 1/1; nonzero, nonexhausted only. The trusted owner must use the independently retained immutable journal descriptor. Leave CS high and wait for READY.
Status while legacy: bit0 feature present; bit1 active; bit2 arm pending;
bit3 sticky fault. Default-off reads zero. Wrong metadata, partial command, or
extra write or trailing partial bits during ARM cannot switch parsers. Exactly 40 synchronized SCK edges are required for the isolated ARM write. No command-byte autodetection.
ARM uses actual write-grant metadata and legacy drain; profile identity and
external wire/source ownership remain the trusted owner contract, not verified
by a metadata match. Initial read and ACK tickets default to 1; explicit independent starting tickets are a trusted owner bind-time contract, not authentication. No implicit rebind.

After ARM chip exclusively routes existing ui4 CSn/ui5 SCK/ui6 MOSI and
uo3 MISO/uo6 IRQ to compact endpoint until deliberate core reset. Host validates
all payload width/count/padding/CRC against immutable session descriptor and
durably records accepted prefix before sending exact six-byte ACK. ACK attests
owner publication, not a proof of host durability. Chip confirms only the
actual firmware write at SRAM +161; missing footer permits read-only C1 query
of the last real committed receipt, never a duplicate ACK. Invalid/aborted
before-ACK frame fails closed. IRQ low on fault; no fake completion.

**Release veto / team obligations**: this is a one-session digital integration
candidate, not unqualified-production firmware. Physical session exclusivity,
source stop/partial UART frame drain, durable retention across resets, fresh
externally monotonic epoch after destructive restart, raw CRC16 aliases
(non-authentication), proactive wrap handling and proven closed/rebind,
bounded real MCU/PC service and CDC/pad timing, independent full frozen
performance gates, area/timing/DRC and team review all remain necessary.
Never reset or reacquire while unresolved custody exists. No board or FPGA
changes or measurements are included; team owns physical follow-up.
