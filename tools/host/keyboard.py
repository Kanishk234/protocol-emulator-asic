"""Text to key reports for programs/usb_ls_keyboard.trw (US layout).

    for value in type_text("Hello"):
        host.push(value)            # each waits until the PC has read the one before

A value is modifiers << 8 | HID key code. 0 means all keys up. A release follows every key, so repeated letters
arrive as separate presses.
"""

SHIFT = 0x02
_PLAIN = {"\n": 0x28, "\t": 0x2B, " ": 0x2C, "-": 0x2D, "=": 0x2E, "[": 0x2F, "]": 0x30, "\\": 0x31, ";": 0x33,
          "'": 0x34, "`": 0x35, ",": 0x36, ".": 0x37, "/": 0x38}
_SHIFTED = dict(zip("!@#$%^&*()", range(0x1E, 0x28))) | {
    "_": 0x2D, "+": 0x2E, "{": 0x2F, "}": 0x30, "|": 0x31, ":": 0x33, '"': 0x34, "~": 0x35, "<": 0x36, ">": 0x37,
    "?": 0x38}


def key(char):
    """The press value for one character."""
    if "a" <= char <= "z":
        return 0x04 + ord(char) - ord("a")
    if "A" <= char <= "Z":
        return SHIFT << 8 | 0x04 + ord(char) - ord("A")
    if "1" <= char <= "9":
        return 0x1E + ord(char) - ord("1")
    if char == "0":
        return 0x27
    if char in _PLAIN:
        return _PLAIN[char]
    if char in _SHIFTED:
        return SHIFT << 8 | _SHIFTED[char]
    raise ValueError(f"no key for {char!r}")


def type_text(text):
    """Press and release values for `text`."""
    return [value for char in text for value in (key(char), 0)]
