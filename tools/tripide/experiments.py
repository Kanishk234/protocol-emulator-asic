"""Bounded, deterministic experiments using the released compiler and model."""

from pathlib import Path
from tempfile import TemporaryDirectory

import tripc
from host.partners import UART_LANE
from kernels.spi_controller import push_transfer
from protomodels import uart
from protomodels.i2c import I2CTarget
from protomodels.i2c_memory import MemoryController
from protomodels.spi import SPITarget
from tripsim import Chip
from tripsim.isa import TAG_CTRL, TAG_DATA, TAG_ERR, TAG_EVENT
from tripsim.vcd import VcdRecorder
from tripide import sandbox

PROGRAMS = Path(__file__).resolve().parents[2] / "programs"
EXAMPLES = {
    "together": ("UART + I²C together", "i2c_controller", "PERIOD", 130),
    "uart": ("UART multicast", "uart_bridge_capture", "BAUD", 115200),
    "spi": ("SPI controller", "spi_controller", "PERIOD", 50),
    "i2c": ("I²C memory target", "i2c_target_eeprom_guard", "ADDR", 0x50),
}
LIMIT = 320_000


def preset(key):
    if key == "sandbox":
        return {"example": key, "source": "program untitled\n",
                "clocks": 100, "watch": "ui0 uo0 uio0 uio_oe0",
                "stimulus": "", "expected": ""}
    _, name, parameter, default = EXAMPLES[key]
    source = (PROGRAMS / f"{name}.trw").read_text(encoding="utf-8")
    return {
        "example": key,
        "source": source + UART_LANE if key == "together" else source,
        "parameter": default,
        "parameter_name": parameter,
        "bytes": "54 52 49 50 57 49 52 45" if key == "together" else "55 a5 3c",
        "fault": False,
    }


def uart_peer(chip, data, baud, fault, trace, step, warnings):
    cpb = 50_000_000 / baud
    chip.settle_inputs(ui=1)
    bad = {1 if len(data) > 1 else 0} if fault else set()
    incoming = uart.encode(data, cpb, bad_stop=bad)
    if len(incoming) + round(20 * cpb) > LIMIT:
        raise ValueError("UART stimulus exceeds the simulation clock limit.")
    echo = bytearray()
    for clock in range(len(incoming) + round(20 * cpb)):
        chip.ui_in = incoming[clock] if clock < len(incoming) else 1
        step()
        echo.append(chip.outputs()[0] & 1)
    decoded = uart.decode(echo, cpb)
    expected_echo = [(value, True) for i, value in enumerate(data) if i not in bad]
    expected_tokens = [(TAG_ERR, value << 1) if i in bad else (TAG_DATA, value)
                       for i, value in enumerate(data)]
    return [
        ("Echo bytes and framing", expected_echo, decoded),
        ("Host token tags and data", expected_tokens,
         [(event["tag"], event["value"]) for event in trace]),
    ]


def spi_peer(chip, data, period, fault, trace, step, warnings):
    peer = SPITarget(first=0xA5)
    push_transfer(chip, data)
    budget = period * (8 * len(data) + 16) + 1000
    for clock in range(min(LIMIT, budget)):
        pins = chip.outputs()[0]
        chip.ui_in = peer.step(pins & 1, pins >> 1 & 1, pins >> 2 & 1)
        step()
        if clock > 50 and len(trace) == len(data) and chip.outputs()[0] & 4:
            break
    else:
        warnings.append(f"SPI exchange did not complete within {min(LIMIT, budget):,} clocks.")
    return [
        ("MOSI received by peer", list(data), peer.received),
        ("MISO host tokens", [(TAG_DATA, value) for value in [0xA5, *data[:-1]]],
         [(event["tag"], event["value"]) for event in trace]),
    ]


def i2c_peer(chip, data, address, fault, trace, step, warnings):
    peer = MemoryController(125, 60)
    peer.write(address, bytes([0x20, *data]))
    peer.random_read(address, 0x20, len(data))
    for _ in range(LIMIT):
        _, outputs, enables = chip.outputs()
        scl = int(peer.scl and not (enables & 2 and not outputs & 2))
        sda = int(peer.sda and not (enables & 1 and not outputs & 1))
        chip.uio_in = 0xFC | scl << 1 | sda
        step()
        peer.step(scl, sda)
        if peer.done():
            break
    else:
        warnings.append(f"I²C peer did not finish within {LIMIT:,} clocks.")
    return [
        ("Readback after repeated START", list(data), [row[1] for row in peer.log if row[0] == "R"]),
        ("Address and write ACKs", [True] * (len(data) + 5),
         [row["acked"] for row in peer.ack_records]),
    ]


def concurrent_peer(chip, data, period, fault, trace, step, warnings):
    """Drive both peers on every model clock, using the FPGA replay's first transaction."""
    reply = [37, 74, 111]
    target = I2CTarget(0x50, read_data=reply)
    commands = [(0, TAG_EVENT), (0xA0, TAG_DATA), (0, TAG_DATA), (0xFF, TAG_DATA), (0x8000, TAG_EVENT),
                (0, TAG_EVENT), (0xA0, TAG_DATA), (5, TAG_DATA), (0, TAG_EVENT), (0xA1, TAG_DATA),
                (0, TAG_CTRL), (0, TAG_CTRL), (1, TAG_CTRL), (0x8000, TAG_EVENT)]
    for value, tag in commands:
        chip.host_push(value, tag)

    baud = 115200
    cpb = 50_000_000 / baud
    incoming = uart.encode(data, cpb)
    uart_end = len(incoming) + round(20 * cpb)
    echo = bytearray()
    transactions = []
    start = None
    chip.settle_inputs(ui=1, uio=0xFF)
    for clock in range(max(uart_end, 155 * period)):
        chip.ui_in = incoming[clock] if clock < len(incoming) else 1
        _, outputs, enables = chip.outputs()
        scl = int(target.scl and not (enables & 2 and not outputs & 2))
        sda = int(target.sda and not (enables & 1 and not outputs & 1))
        chip.uio_in = 0xFC | scl << 1 | sda
        step()
        echo.append(chip.outputs()[0] & 1)
        log_size = len(target.log)
        target.step(scl, sda)
        if len(target.log) != log_size:
            if target.log[-1] == ("START",) and start is None:
                start = clock
            elif target.log[-1] == ("STOP",) and start is not None:
                transactions.append((start, clock))
                start = None

    def toggled(samples, first, last):
        return any(samples[i - 1] != samples[i] for i in range(first + 1, min(last, len(samples))))

    overlap = any(toggled(incoming, first, last) and toggled(echo, first, last)
                  for first, last in transactions)

    decoded = uart.decode(echo, cpb)
    return [
        ("UART reply (bit 5 flipped)",
         {"text": "".join(chr(value ^ 0x20) for value in data), "valid frames": True},
         {"text": "".join(chr(value) for value, _ in decoded),
          "valid frames": all(valid for _, valid in decoded)}),
        ("I²C write bytes received by the target", [0, 0xFF, 5], target.received),
        ("I²C ACK bits and read bytes returned to host", [(TAG_DATA, value) for value in [0] * 6 + reply],
         [(event["tag"], event["value"]) for event in trace]),
        ("I²C transactions ended with STOP", 2, target.log.count(("STOP",))),
        ("UART input and output both switched during the I²C exchange", True,
         overlap),
    ]


PEERS = {"uart": uart_peer, "spi": spi_peer, "i2c": i2c_peer, "together": concurrent_peer}
SIGNALS = {
    "uart": {"rx": lambda c: c.ui_in & 1, "echo": lambda c: c.outputs()[0] & 1},
    "spi": {"sck": lambda c: c.outputs()[0] & 1, "mosi": lambda c: c.outputs()[0] >> 1 & 1,
            "cs_n": lambda c: c.outputs()[0] >> 2 & 1, "miso": lambda c: c.ui_in & 1},
    "i2c": {"scl": lambda c: c.uio_in >> 1 & 1, "sda": lambda c: c.uio_in & 1},
}
SIGNALS["together"] = {
    "uart_rx": SIGNALS["uart"]["rx"],
    "uart_tx": SIGNALS["uart"]["echo"],
    **SIGNALS["i2c"],
}


def run(session, *, simulate=True):
    """Return the actual compiler report and optional checked model trace."""
    if not isinstance(session, dict):
        raise ValueError("Expected a JSON session object.")
    key = session.get("example")
    if not isinstance(key, str) or (key != "sandbox" and key not in EXAMPLES):
        raise ValueError("Choose a known experiment.")
    source = session.get("source")
    if not isinstance(source, str) or not 0 < len(source) <= 48_000:
        raise ValueError("Firmware source must contain 1 to 48,000 characters.")
    if key == "sandbox":
        image, report = _compile(source, "sandbox.trw")
    else:
        _, name, parameter_name, _ = EXAMPLES[key]
        parameter = session.get("parameter")
        low, high = {"uart": (9600, 1_000_000), "spi": (10, 4096), "i2c": (8, 119),
                     "together": (130, 500)}[key]
        if type(parameter) is not int or not low <= parameter <= high:
            raise ValueError(f"{parameter_name} must be an integer from {low} to {high}.")
        image, report = _compile(source, f"{name}.trw", {parameter_name: parameter})
    result = {"image": image, "report": report}
    if not simulate:
        return result

    if key == "sandbox":
        clocks, events, expected, signals = sandbox.configure(session)
    else:
        data, fault = _peer_inputs(key, session)
        signals = SIGNALS[key]

    chip = Chip(lanes=2, host_fifo_depth=1)
    tripc.load(chip, image)
    recorder = VcdRecorder(signals)
    trace = []

    def step(external_uio=None):
        chip.step()
        if external_uio is not None:
            sandbox.resolve_uio(chip, external_uio)
        recorder(chip)
        while chip.host_out:
            tag, value = chip.host_out.popleft()
            trace.append({"time_ns": chip.cycle * 20, "tag": tag, "value": value})

    warnings = []
    if key == "sandbox":
        checks = sandbox.simulate(chip, step, clocks, events, expected, trace)
    else:
        checks = PEERS[key](chip, data, parameter, fault, trace, step, warnings)
    return result | _results(chip, recorder, checks, trace, warnings)


def _compile(source, filename, parameters=None):
    try:
        return tripc.compile_text(source, parameters, file=filename)
    except (ArithmeticError, RecursionError) as exc:
        raise ValueError(f"Cannot evaluate firmware expression: {exc}.") from exc


def _peer_inputs(key, session):
    payload = session.get("bytes")
    if not isinstance(payload, str) or len(payload) > 128:
        raise ValueError("Enter a short hexadecimal byte sequence.")
    try:
        data = bytes.fromhex(payload)
    except ValueError as exc:
        raise ValueError("Enter hexadecimal bytes, for example 55 a5 3c.") from exc
    if not 1 <= len(data) <= (8 if key == "i2c" else 16):
        raise ValueError("Enter 1–8 bytes for I²C or 1–16 bytes for UART/SPI.")
    fault = session.get("fault", False)
    if type(fault) is not bool or fault and key != "uart":
        raise ValueError("Stop-bit faults are available only in the UART experiment.")

    return data, fault


def _results(chip, recorder, checks, trace, warnings):
    with TemporaryDirectory() as temp:
        path = Path(temp) / "pins.vcd"
        recorder.write(path)
        vcd = path.read_text(encoding="utf-8")
    verdicts = [{"label": label, "expected": expected, "observed": found,
                 "pass": expected == found} for label, expected, found in checks]
    warnings = warnings + [f"U{unit} {name}" for unit, pin in enumerate(chip.pins)
                           for name in ("OVERRUN", "LATE") if pin.flags.get(name)]
    return {
        "checks": verdicts,
        "warnings": warnings,
        "passed": all(check["pass"] for check in verdicts) and not warnings,
        "tokens": trace,
        "signals": list(recorder.signals),
        "edges": recorder.changes,
        "end_ns": recorder.end_ns,
        "vcd": vcd,
    }
