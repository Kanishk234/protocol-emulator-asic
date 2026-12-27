"""Text for the screen of fpga/pynq-z2/text_screen.v: 5 rows of 20 characters, sent by programs/uart.trw at 115200 baud."""

from textwrap import wrap

COLUMNS, ROWS = 20, 5


def layout(text):
    """The bytes that clear the screen and write `text` in the middle of it. Raises if it does not fit."""
    text = " ".join(text.upper().split())
    if not all(" " <= char <= "_" for char in text):
        raise ValueError("the screen has only capital letters, digits and common signs")
    lines = wrap(text, COLUMNS, break_long_words=True, break_on_hyphens=False)
    if len(lines) > ROWS:
        raise ValueError(f"the screen has {ROWS} rows of {COLUMNS} characters")
    rows = [""] * ((ROWS - len(lines)) // 2) + [" " * ((COLUMNS - len(line)) // 2) + line for line in lines]
    return b"\x0c" + "\n".join(rows).encode("ascii")
