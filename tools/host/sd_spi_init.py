"""Host sequence for the sd_spi_init.trw v2-card initialization transport."""

from enum import IntEnum
from time import monotonic, sleep

from tripwire_spec import TAGS


class Command(IntEnum):
    CMD0 = 0
    CMD8 = 1
    CMD55 = 2
    ACMD41 = 3
    CMD58 = 4


def exchange_window(host, command, *, timeout=0.1):
    """Send one selector to loaded firmware and drain the full 14-byte window."""
    deadline = monotonic() + timeout
    while not host.push(command, tag=TAGS["EVENT"]):
        if monotonic() >= deadline:
            raise TimeoutError(f"{command.name}: host input blocked")
        sleep(0.0001)
    result = bytearray()
    while len(result) < 14:
        if monotonic() >= deadline:
            raise TimeoutError(f"{command.name}: incomplete firmware response")
        token = host.pop()
        if token is None:
            sleep(0.0001)
            continue
        tag, word = token
        if tag != TAGS["DATA"]:
            raise ValueError(f"{command.name}: unexpected output token {tag}")
        result.extend(word.to_bytes(2, "big"))
    return bytes(result)


def _response(exchange, command, *, status, tail_bytes=0):
    window = exchange(command)
    # N_CR is at most eight bytes. A valid R1 starts with a zero bit.
    for offset, r1 in enumerate(window[:9]):
        if r1 & 0x80:
            continue
        if r1 not in status:
            raise ValueError(f"{command.name}: unexpected R1 0x{r1:02x}")
        tail = window[offset + 1:offset + 1 + tail_bytes]
        if len(tail) != tail_bytes:
            raise ValueError(f"{command.name}: truncated response")
        return r1, tail
    raise TimeoutError(f"{command.name}: no R1")


def initialize_sd_spi(exchange, *, max_attempts=100, retry_delay=0.01, wait=sleep):
    """Initialize a powered, v2-capable card and return (OCR, block_addressed).

    The caller provides an exchange function taking a Command and returning
    the 14-byte response window. Allow the card's power-up interval before
    calling. The attempt limit bounds cards that stay idle after ACMD41.
    """
    if max_attempts < 1 or retry_delay < 0:
        raise ValueError("positive attempt limit and nonnegative retry delay required")
    _response(exchange, Command.CMD0, status=(1,))
    _, r7 = _response(exchange, Command.CMD8, status=(1,), tail_bytes=4)
    if int.from_bytes(r7, "big") & 0xFFF != 0x1AA:
        raise ValueError("CMD8: voltage or check pattern mismatch")

    for attempt in range(max_attempts):
        _response(exchange, Command.CMD55, status=(1,))
        r1, _ = _response(exchange, Command.ACMD41, status=(0, 1))
        if r1 == 0:
            break
        if attempt + 1 == max_attempts:
            raise TimeoutError("ACMD41: card stayed idle")
        wait(retry_delay)

    _, response = _response(exchange, Command.CMD58, status=(0,), tail_bytes=4)
    ocr = int.from_bytes(response, "big")
    if not ocr & (1 << 31):
        raise ValueError("CMD58: OCR power-up status is clear")
    if not ocr & 0x00300000:
        raise ValueError("CMD58: OCR excludes the 3.3 V supply range")
    return ocr, bool(ocr & (1 << 30))
