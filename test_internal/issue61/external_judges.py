"""Thin glue helpers for external Issue #61 protocol judges.

These helpers deliberately contain NO protocol CRC, FCS, bit-unpacking, or
frame-resynchronization logic. All wire decoding is performed by upstream
`sigrok-cli` decoders (`uart`, `sbus_futaba`, `cjtag`), and all packet/checksum
validation is performed by upstream packages (`dynamixel-sdk`, `pyprofibus`).
"""

import re


class _MemoryPort:
    """Minimal read/write byte queue matching ROBOTIS dynamixel-sdk's PortHandler duck type."""

    def __init__(self, rx_bytes=b""):
        self._rx = bytearray(rx_bytes)
        self.tx = bytearray()
        self.is_using = False
        self.baudrate = 1000000

    def getBaudRate(self):
        return self.baudrate

    def setPacketTimeoutMillis(self, _msec):
        pass

    def readPort(self, length):
        chunk = bytes(self._rx[:length])
        del self._rx[:length]
        return list(chunk)

    def writePort(self, packet):
        self.tx.extend(packet)
        return len(packet)

    def clearPort(self):
        self._rx.clear()

    def getTimeSinceStart(self):
        return 0.0

    def setPacketTimeout(self, _packet_length):
        pass

    def isPacketTimeout(self):
        return len(self._rx) == 0


def parse_uart_stage1(data_stdout, warn_stdout=""):
    """Parse separate `sigrok-cli` UART data and warning streams into bytes.

    Calling `rx-data` and `rx-parity-err:rx-warning:rx-break` separately prevents
    hex byte `0xFE` (e.g. Dynamixel broadcast ID) from colliding with `"FE"` (Frame error).
    Raises AssertionError if `warn_stdout` contains any non-empty `uart-*` annotation.
    """
    warnings = [
        line.strip()
        for line in warn_stdout.splitlines()
        if line.strip().startswith("uart-")
    ]
    if warnings:
        raise AssertionError(f"sigrok UART warnings: {warnings}")
    raw = []
    for line in data_stdout.splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.search(r"uart-\d+:\s*([0-9A-Fa-f]{2})\b", s)
        if m:
            raw.append(int(m.group(1), 16))
    return bytes(raw)


def decode_uart_stage1_strict(decode_fn, vcd, decoder):
    """Run Stage-1 `sigrok-cli -P uart:...` with separate data and warning annotation passes."""
    data_out = decode_fn(vcd, decoder, "uart=rx-data", required=True)
    warn_out = decode_fn(vcd, decoder, "uart=rx-parity-err:rx-warnings:rx-break", required=True)
    return parse_uart_stage1(data_out, warn_out)


def decode_sbus_strict(decode_fn, vcd, baud=100000):
    """Invoke `sbus_futaba` per annotation class via `decode_fn(vcd, decoder, annotation, required=True)`.

    Avoids ambiguous mixing of header/footer/channel/digital/flag integers in a single text stream.
    """
    base = f"uart:rx=DATA:baudrate={baud}:data_bits=8:parity=even:stop_bits=2:invert_rx=yes,sbus_futaba"
    def items(ann):
        text = decode_fn(vcd, base, f"sbus_futaba={ann}", required=True)
        out = []
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("sbus_futaba-") and ": " in s:
                out.append(s.split(": ", 1)[1])
        return out

    return {
        "headers": [int(x, 16) for x in items("header")],
        "channels": [int(x) for x in items("proportional")],
        "digital": [int(x) for x in items("digital")],
        "framelost": [int(x) for x in items("framelost")],
        "failsafe": [int(x) for x in items("failsafe")],
        "footers": [int(x, 16) for x in items("footer")],
        "warnings": items("warning"),
    }


def parse_sbus_annotations(stdout):
    """Parse `sigrok-cli -P uart:...,sbus_futaba -A sbus_futaba=...` stdout.

    Returns dict with keys: headers, channels, digital, framelost, failsafe, footers, warnings.
    """
    out = {
        "headers": [],
        "channels": [],
        "digital": [],
        "framelost": [],
        "failsafe": [],
        "footers": [],
        "warnings": [],
    }
    for line in stdout.splitlines():
        s = line.strip()
        if not s or not s.startswith("sbus_futaba-"):
            continue
        if ": " not in s:
            continue
        _, body = s.split(": ", 1)
        low = body.lower()
        if any(tok in low for tok in ("unexpected", "invalid", "excess", "unprocessed", "break", "low ", "high ")):
            out["warnings"].append(body)
        elif body.startswith("0x"):
            val = int(body, 16)
            # sbus_futaba emits header before the 16 proportional channels and footer after.
            if len(out["headers"]) == len(out["footers"]):
                out["headers"].append(val)
            else:
                out["footers"].append(val)
        elif re.fullmatch(r"\d+", body):
            # Track exact annotation stream order using separate annotation call if needed.
            out["channels"].append(int(body))
    return out


def parse_sbus_frames_strict(stdout):
    """Parse `sigrok-cli -P uart:...,sbus_futaba` when invoked with separate annotation names.

    Expects lines prefixed by annotation class via `-A` or raw class output from
    `parse_sbus_class(decode_fn, class_name)` helper.
    """
    values = []
    for line in stdout.splitlines():
        s = line.strip()
        if not s or ": " not in s:
            continue
        _, body = s.split(": ", 1)
        values.append(body)
    return values


def parse_cjtag_idcodes(stdout):
    """Extract OScan1 DR TDO bitstrings from `sigrok-cli -P cjtag:...` stdout."""
    seen_oscan1 = False
    dr_tdo = []
    for line in stdout.splitlines():
        s = line.strip()
        if "OSCAN1" in s:
            seen_oscan1 = True
        m = re.search(r"DR TDO:\s*([01]+)\s*\((0x[0-9A-Fa-f]+)\),\s*(\d+)\s*bits", s)
        if m:
            dr_tdo.append((m.group(1), int(m.group(2), 16), int(m.group(3))))
    return seen_oscan1, dr_tdo


def judge_dynamixel2_rx(raw_bytes):
    """Validate a raw Dynamixel Protocol 2.0 status packet using official ROBOTIS dynamixel-sdk.

    Returns `(rxpacket, result, error)`. Non-zero `result` (e.g. COMM_RX_CORRUPT)
    indicates rejection by the official SDK.
    """
    from dynamixel_sdk import PKT_ERROR, Protocol2PacketHandler

    handler = Protocol2PacketHandler()
    port = _MemoryPort(raw_bytes)
    rxpacket, result = handler.rxPacket(port, False)
    error = rxpacket[PKT_ERROR] if result == 0 and len(rxpacket) > PKT_ERROR else 0
    return rxpacket, result, error


def build_dynamixel2_tx(packet_id, instruction, params=()):
    """Build a framed, stuffed, CRC-16'd Dynamixel Protocol 2.0 packet via official dynamixel-sdk."""
    from dynamixel_sdk import (
        PKT_HEADER0,
        PKT_ID,
        PKT_INSTRUCTION,
        PKT_LENGTH_H,
        PKT_LENGTH_L,
        PKT_PARAMETER0,
        Protocol2PacketHandler,
    )

    length = len(params) + 3
    txpacket = [0] * (PKT_PARAMETER0 + len(params) + 2)
    txpacket[PKT_HEADER0:PKT_ID] = [0xFF, 0xFF, 0xFD, 0x00]
    txpacket[PKT_ID] = packet_id
    txpacket[PKT_LENGTH_L] = length & 0xFF
    txpacket[PKT_LENGTH_H] = (length >> 8) & 0xFF
    txpacket[PKT_INSTRUCTION] = instruction
    for i, b in enumerate(params):
        txpacket[PKT_PARAMETER0 + i] = b
    handler = Protocol2PacketHandler()
    port = _MemoryPort()
    res = handler.txPacket(port, txpacket)
    if res != 0:
        raise RuntimeError(f"dynamixel-sdk txPacket failed with result={res}")
    return bytes(port.tx)


def judge_profibus_sd1(raw_bytes):
    """Parse and validate a raw PROFIBUS FDL telegram using upstream pyprofibus.

    Raises `pyprofibus.fdl.FdlError` (or IndexError/ValueError) on invalid framing,
    length, ED, or FCS.
    """
    from pyprofibus.fdl import FdlTelegram

    return FdlTelegram.fromRawData(bytes(raw_bytes))
