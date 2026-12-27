"""HDMI-CEC for programs/hdmi_cec.trw: build messages, explain them, and hold a conversation with a TV.

The chip does the wire: every bit time, the confirmations, and stopping when another device talks. Here are the
words: what to say, what to answer when the TV asks, and when to say it again. tv_remote.py puts buttons on it.
"""

from collections import deque
from time import monotonic, sleep

from tripwire_spec import TAGS

BIT_US = 2400
TV, PLAYBACK, EVERYONE = 0, 4, 15

IMAGE_ON, STANDBY, ACTIVE_SOURCE = 0x04, 0x36, 0x82
PRESS, RELEASE = 0x44, 0x45
GIVE_ADDRESS, ADDRESS, GIVE_NAME, NAME = 0x83, 0x84, 0x46, 0x47
GIVE_VENDOR, VENDOR, GIVE_POWER, POWER = 0x8C, 0x87, 0x8F, 0x90
GET_VERSION, VERSION, ABORT, REFUSED = 0x9F, 0x9E, 0xFF, 0x00
REQUEST_SOURCE, SET_PATH, MENU, MENU_STATUS, INPUT = 0x85, 0x86, 0x8D, 0x8E, 0x80

OPCODES = {
    IMAGE_ON: "turn on", STANDBY: "go to standby", ACTIVE_SOURCE: "I am the picture source", PRESS: "button pressed",
    RELEASE: "button released", GIVE_ADDRESS: "where are you plugged in?", ADDRESS: "where I am plugged in",
    GIVE_NAME: "what is your name?", NAME: "my name", GIVE_VENDOR: "who made you?", VENDOR: "my maker",
    GIVE_POWER: "are you on?", POWER: "my power state", GET_VERSION: "which CEC version?", VERSION: "my CEC version",
    ABORT: "test message", REFUSED: "I do not do that", REQUEST_SOURCE: "who sends the picture?",
    SET_PATH: "show this input", MENU: "menu?", MENU_STATUS: "menu state",
    INPUT: "the input was changed"}
KEYS = {
    0x00: "OK", 0x01: "up", 0x02: "down", 0x03: "left", 0x04: "right", 0x09: "home", 0x0D: "back", 0x30: "channel up",
    0x31: "channel down", 0x35: "info", 0x40: "power", 0x41: "volume up", 0x42: "volume down", 0x43: "mute",
    0x44: "play", 0x45: "stop", 0x46: "pause", 0x48: "rewind", 0x49: "fast forward", 0x4B: "forward",
    0x4C: "backward", 0x71: "blue", 0x72: "red", 0x73: "green", 0x74: "yellow"} | {0x20 + n: str(n) for n in range(10)}
VOLUME_UP, VOLUME_DOWN, MUTE = 0x41, 0x42, 0x43
VENDORS = {0x00E091: "LG", 0x0000F0: "Samsung", 0x080046: "Sony", 0x008045: "Panasonic", 0x00903E: "Philips",
           0x000039: "Toshiba", 0x08001F: "Sharp", 0x6B746D: "Vizio", 0x8AC72E: "Roku"}
POWER_STATES = {0: "on", 1: "in standby", 2: "turning on", 3: "turning off"}


def quiet(bits, tick=50):
    """The CTRL word that starts a frame: how many bit times the wire must have been quiet, in steps of 120 clocks.

    `tick` is the TICK of hdmi_cec.trw, the clocks in a microsecond.
    """
    return round(bits * BIT_US * tick / 120)


def words(frame):
    """The DATA words of hdmi_cec.trw for one frame of 1 to 16 bytes, header first."""
    if not 1 <= len(frame) <= 16:
        raise ValueError(f"a CEC frame has 1 to 16 bytes, not {len(frame)}")
    return [byte << 8 | (i == len(frame) - 1) << 7 | 0x60 for i, byte in enumerate(frame)]


def explain(frame):
    """What a frame says, in plain words."""
    if len(frame) == 1:
        return "are you there?" if frame[0] >> 4 != frame[0] & 15 else f"is number {frame[0] & 15} free?"
    code, rest = frame[1], frame[2:]
    text = OPCODES.get(code, f"message {code:02X}")
    if code == PRESS and rest:
        return f"button: {KEYS.get(rest[0], f'{rest[0]:02X}')}"
    if code == VENDOR and len(rest) == 3:
        number = int.from_bytes(rest, "big")
        return f"I am made by {VENDORS.get(number, f'{number:06X}')}"
    if code == POWER and rest:
        return f"I am {POWER_STATES.get(rest[0], rest[0])}"
    if code == NAME:
        return f"my name is {bytes(rest).decode('ascii', 'replace')}"
    if code == REFUSED and rest:
        return f"I do not do that ({OPCODES.get(rest[0], f'{rest[0]:02X}')})"
    return text


class Wire:
    """Turns the HOST_OUT tokens of hdmi_cec.trw into frames: (bytes, confirmed, complete).

    A block that is not confirmed ends the frame, because its sender must stop there.
    """

    def __init__(self):
        self.blocks = None

    def take(self, tag, data):
        if tag == TAGS["EVENT"]:                            # a start bit. A frame that it cuts off is reported too
            cut, self.blocks = self.blocks, bytearray()
            return (bytes(cut), True, False) if cut else None
        if self.blocks is None:
            return None
        self.blocks.append(data >> 2)
        confirmed = data & 1 == (self.blocks[0] & 15 == EVERYONE)       # to everyone, a 0 means "refused"
        last = bool(data >> 1 & 1)
        if confirmed and not last:
            return None
        frame, self.blocks = bytes(self.blocks), None
        return frame, confirmed, last


class Remote:
    """A playback device called `name`, on HDMI input `port` of a TV.

    `board` needs push(data, tag) and pop(), and runs hdmi_cec.trw with ADDR = PLAYBACK. `log(entry)` is called for
    every message on the wire: dict(ours, hex, text, confirmed, sender, receiver, tries).
    """

    TRIES = 5

    def __init__(self, board, port=1, name="TRIPWIRE", log=lambda entry: None, restart=lambda: None, tick=50,
                 clock=monotonic, wait=lambda: sleep(0.002)):
        self.board, self.log, self.restart, self.tick, self.clock, self.wait = board, log, restart, tick, clock, wait
        self.place, self.name = bytes([port << 4, 0]), name.encode("ascii")[:14]
        self.wire, self.outbox = Wire(), deque()
        self.heard, self.met = clock(), False

    # ------------------------------------------------------------ what we say
    def say(self, receiver, *message):
        """Queue a message: the bytes after the header."""
        self.outbox.append(bytes([PLAYBACK << 4 | receiver, *message]))

    def introduce(self):
        self.say(PLAYBACK)                                  # is our address free? Nobody should confirm this
        self.say(TV, GIVE_VENDOR)

    def _meet(self):
        """The TV has confirmed something for the first time, or again after a silence: it may have been plugged in."""
        self.say(EVERYONE, ADDRESS, *self.place, 4)         # 4: a playback device
        self.say(TV, NAME, *self.name)

    def turn_on(self):
        self.say(TV, IMAGE_ON)
        self.say(EVERYONE, ACTIVE_SOURCE, *self.place)

    def turn_off(self):
        self.say(TV, STANDBY)

    def press(self, key):
        self.say(TV, PRESS, key)
        self.say(TV, RELEASE)

    def ask(self):
        self.say(TV, GIVE_VENDOR)
        self.say(TV, GIVE_POWER)

    # ------------------------------------------------------------ what we answer
    def answer(self, frame):
        sender, receiver, code = frame[0] >> 4, frame[0] & 15, frame[1] if len(frame) > 1 else None
        if code is None or sender == PLAYBACK:
            return
        if code == SET_PATH and frame[2:4] == self.place:
            self.say(EVERYONE, ACTIVE_SOURCE, *self.place)
        if receiver != PLAYBACK or sender == EVERYONE:
            return
        if code == GIVE_NAME:
            self.say(sender, NAME, *self.name)
        elif code == GIVE_ADDRESS:
            self.say(EVERYONE, ADDRESS, *self.place, 4)
        elif code == GIVE_POWER:
            self.say(sender, POWER, 0)
        elif code == GET_VERSION:
            self.say(sender, VERSION, 4)                    # 1.3a
        elif code == MENU:
            self.say(sender, MENU_STATUS, 0)                # yes: send us the keys of the TV's remote
        elif code not in (PRESS, RELEASE, STANDBY, NAME, POWER, VERSION, VENDOR, REFUSED):
            self.say(sender, REFUSED, code, 0)              # also "who made you?": we have no maker number

    # ------------------------------------------------------------ the wire
    def _listen(self):
        """Take what the chip has seen, up to the end of a frame of our own: that returns (frame, confirmed)."""
        while (token := self.board.pop()) is not None:
            self.heard = self.clock()
            seen = self.wire.take(*token)
            if seen is None:
                continue
            frame, confirmed, complete = seen
            if frame[0] >> 4 == PLAYBACK:
                return frame, confirmed and complete
            self._log(frame, confirmed and complete, 1)
            if complete and (confirmed or frame[0] & 15 == EVERYONE):
                self.answer(frame)
        return None

    def _log(self, frame, confirmed, tries):
        self.log(dict(ours=frame[0] >> 4 == PLAYBACK, hex=frame.hex(" ").upper(), text=explain(frame), tries=tries,
                      confirmed=confirmed, sender=frame[0] >> 4, receiver=frame[0] & 15))

    def _send(self, frame):
        """One try: True confirmed, False not, None if another device was talking."""
        self.board.push(quiet(7, self.tick), TAGS["CTRL"])
        for word in words(frame):
            self.board.push(word, TAGS["DATA"])
        start = self.heard = self.clock()
        while self.clock() - self.heard < 0.15:             # a waiting frame starts at most 50 ms after the last one
            result = self._listen()
            if result is not None and frame.startswith(result[0]):
                return result[1]
            self.wait()
        if self.heard == start:                             # not even our own start bit: the wire was stuck
            self.restart()
            self.wire = Wire()
        return None

    def start_over(self):
        """The chip has been loaded again."""
        self.wire = Wire()

    def work(self):
        """Listen, and send one message if there is one. Call this again and again. True if it sent something."""
        self._listen()
        if not self.outbox:
            return False
        frame, confirmed, tries = self.outbox.popleft(), None, 0
        while not confirmed and tries < (1 if len(frame) == 1 else self.TRIES):
            confirmed = self._send(frame)
            tries += 1
        self._log(frame, bool(confirmed), tries)
        if frame[0] & 15 == TV:
            if confirmed and not self.met:
                self._meet()
            self.met = bool(confirmed)
        return True
