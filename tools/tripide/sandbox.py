"""Parse clock-indexed sandbox stimulus and observe selected pads."""

import re
from collections import defaultdict

from tripsim.isa import TAGS

PAD = re.compile(r"(ui|uo|uio|uio_oe)[0-7]\Z")
NUMBER = re.compile(r"(?:[0-9]+|0[xX][0-9a-fA-F]+)\Z")
MAX_CLOCKS = 20_000


def _number(text, maximum):
    if NUMBER.fullmatch(text) and len(text) <= 10:
        value = int(text, 16 if text.lower().startswith("0x") else 10)
        if value <= maximum:
            return value
    raise ValueError(f"expected a decimal or hex integer from 0 to {maximum}")


def _rows(session, field):
    text = session.get(field, "")
    if not isinstance(text, str) or len(text) > 12_000:
        raise ValueError(f"{field} must be text of at most 12,000 characters.")
    for lineno, line in enumerate(text.splitlines(), 1):
        words = line.partition("#")[0].split()
        if words:
            yield lineno, words


def _token(tag, value):
    if tag.upper() not in TAGS:
        raise ValueError("tag must be DATA, CTRL, EVENT, or ERR")
    return TAGS[tag.upper()], _number(value, 0xffff)


def configure(session):
    clocks = session.get("clocks")
    if type(clocks) is not int or not 1 <= clocks <= MAX_CLOCKS:
        raise ValueError(f"Run length must be 1 to {MAX_CLOCKS:,} clocks.")
    watch = session.get("watch")
    pads = watch.split() if isinstance(watch, str) and len(watch) <= 100 else []
    if not 1 <= len(pads) <= 8 or len(set(pads)) != len(pads) or not all(
        PAD.fullmatch(pad) for pad in pads
    ):
        raise ValueError("Watch 1–8 distinct pins such as ui0 uo0 uio0 uio_oe0.")

    events = defaultdict(list)
    for lineno, words in _rows(session, "stimulus"):
        try:
            if len(words) == 3 and words[1] in ("ui", "uio"):
                action = (words[1], _number(words[2], 0xff))
            elif len(words) == 4 and words[1] == "host":
                action = ("host", *_token(*words[2:]))
            else:
                raise ValueError("use CLOCK ui BYTE, CLOCK uio BYTE, or CLOCK host TAG VALUE")
            events[_number(words[0], clocks - 1)].append(action)
        except ValueError as exc:
            raise ValueError(f"Stimulus line {lineno}: {exc}.") from exc

    expected = []
    for lineno, words in _rows(session, "expected"):
        try:
            if len(words) != 2:
                raise ValueError("use TAG VALUE")
            expected.append(_token(*words))
        except ValueError as exc:
            raise ValueError(f"Expected output line {lineno}: {exc}.") from exc
    return clocks, events, expected, {pad: _probe(pad) for pad in pads}


def _probe(pad):
    kind, bit = pad[:-1], int(pad[-1])

    def level(chip):
        if kind == "ui":
            return chip.ui_in >> bit & 1
        uo, _, enables = chip.outputs()
        if kind == "uo":
            return uo >> bit & 1
        if kind == "uio_oe":
            return enables >> bit & 1
        return chip.uio_in >> bit & 1

    return level


def resolve_uio(chip, external):
    _, outputs, enables = chip.outputs()
    chip.uio_in = (outputs & enables) | (external & ~enables)


def simulate(chip, step, clocks, events, expected, trace):
    external_uio = chip.uio_in
    for clock in range(clocks):
        for kind, *args in events.get(clock, ()):
            if kind == "host":
                tag, value = args
                chip.host_push(value, tag)
            elif kind == "ui":
                chip.ui_in = args[0]
            else:
                external_uio = args[0]
        resolve_uio(chip, external_uio)
        if clock == 0:
            chip.settle_inputs()
        step(external_uio)
    if not expected:
        return []
    return [("Host output tokens", expected, [(e["tag"], e["value"]) for e in trace])]
