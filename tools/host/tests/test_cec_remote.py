"""host/cec.py against a TV that works in whole messages. tools/kernels/tests/test_cec.py has the real firmware."""

import json
import threading
from time import monotonic
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from host.cec import MUTE, PLAYBACK, TV, Remote, Wire, explain, quiet, words
from host.screen import layout
from host.tv_remote import Session, server
from tripwire_spec import TAGS


class FakeTv:
    """Takes the tokens of hdmi_cec.trw and gives back what it would report. `deaf` first tries are not confirmed."""

    def __init__(self, deaf=0, answers=None):
        self.deaf, self.answers, self.out, self.block, self.heard = deaf, answers or {}, [], bytearray(), []
        self.dropped = False

    def push(self, data, tag):
        if tag == TAGS["CTRL"]:
            assert data == quiet(7)
            self.block, self.dropped = bytearray(), False
            self.out.append((TAGS["EVENT"], 0))
            return True
        if self.dropped:
            return True
        self.block.append(data >> 8)
        last, everyone = data >> 7 & 1, self.block[0] & 15 == 15
        ack = int(everyone or self.deaf > 0 or self.block[0] & 15 == PLAYBACK)
        self.out.append((TAGS["DATA"], data >> 8 << 2 | last << 1 | ack))
        if ack and not everyone:
            self.deaf, self.dropped = self.deaf - 1, True
        elif last:
            self.heard.append(bytes(self.block))
            for frame in self.answers.get(bytes(self.block[1:]), []):
                self.speak(frame)
        return True

    def speak(self, frame):
        self.out.append((TAGS["EVENT"], 0))
        for i, byte in enumerate(frame):
            ack = int(frame[0] & 15 == 15)
            self.out.append((TAGS["DATA"], byte << 2 | (i == len(frame) - 1) << 1 | ack))

    def pop(self):
        return self.out.pop(0) if self.out else None


def talk(tv, *say, turns=12, met=True):
    log, now = [], [0.0]
    remote = Remote(tv, log=log.append, clock=lambda: now[0], wait=lambda: now.__setitem__(0, now[0] + 0.01))
    remote.met = met
    for message in say:
        message(remote)
    for _ in range(turns):
        remote.work()
    return log


def test_words():
    assert words(b"\x40\x04") == [0x4060, 0x04E0] and quiet(7) == 7000
    with pytest.raises(ValueError):
        words(bytes(17))


def test_who_are_you():
    tv = FakeTv(answers={b"\x8c": [b"\x0f\x87\x00\xe0\x91"], b"\x8f": [b"\x04\x90\x00"]})
    log = talk(tv, Remote.ask)
    assert [(e["ours"], e["text"], e["confirmed"]) for e in log] == [
        (True, "who made you?", True), (False, "I am made by LG", True),
        (True, "are you on?", True), (False, "I am on", True)]


def test_says_it_again_until_confirmed():
    log = talk(FakeTv(deaf=2), Remote.turn_off)
    assert [(e["hex"], e["confirmed"], e["tries"]) for e in log] == [("40 36", True, 3)]
    log = talk(FakeTv(deaf=99), Remote.turn_off)
    assert [(e["hex"], e["confirmed"], e["tries"]) for e in log] == [("40 36", False, 5)]


def test_answers_the_questions_of_a_tv():
    tv = FakeTv()
    for question in (b"\x04\x46", b"\x04\x83", b"\x04\x8f", b"\x04\x9f", b"\x04\x8d\x02", b"\x04\x8c", b"\x04\x44\x01",
                     b"\x0f\x86\x10\x00", b"\x0f\x86\x20\x00", b"\x05\x46", b"\x04"):
        tv.speak(question)
    talk(tv)
    assert tv.heard == [b"\x40\x47TRIPWIRE", b"\x4f\x84\x10\x00\x04", b"\x40\x90\x00", b"\x40\x9e\x04", b"\x40\x8e\x00",
                        b"\x40\x00\x8c\x00", b"\x4f\x82\x10\x00"]


def test_keys_and_introduction():
    tv = FakeTv()
    log = talk(tv, Remote.introduce, lambda r: r.press(MUTE), met=False)
    assert tv.heard == [b"\x40\x8c", b"\x40\x44\x43", b"\x40\x45", b"\x4f\x84\x10\x00\x04", b"\x40\x47TRIPWIRE"]
    assert log[0]["hex"] == "44" and not log[0]["confirmed"] and log[0]["tries"] == 1


def test_a_silent_wire_restarts_the_chip():
    class Dead(FakeTv):
        def push(self, data, tag):
            return True
    restarts, now = [], [0.0]
    remote = Remote(Dead(), restart=lambda: restarts.append(1), clock=lambda: now[0],
                    wait=lambda: now.__setitem__(0, now[0] + 0.01))
    remote.say(TV, 0x36)
    remote.work()
    assert len(restarts) == Remote.TRIES


def test_explain_and_cut_frames():
    assert explain(b"\x04\x44\x00") == "button: OK" and explain(b"\x04\x99") == "message 99"
    wire = Wire()
    tokens = [(2, 0), (0, 0x40 << 2), (2, 0), (0, 0x0F << 2 | 1), (0, 0x36 << 2 | 3), (0, 0)]
    event = {2: TAGS["EVENT"], 0: TAGS["DATA"]}
    seen = [wire.take(event[tag], data) for tag, data in tokens]
    assert [s for s in seen if s] == [(b"\x40", True, False), (b"\x0f\x36", True, True)]


def test_web_page_buttons_and_log():
    tv = FakeTv(answers={b"\x8c": [b"\x0f\x87\x00\xe0\x91"]})
    session = Session(lambda log: Remote(tv, log=log))
    web = server(session, ("127.0.0.1", 0))
    base = f"http://127.0.0.1:{web.server_port}/"
    threading.Thread(target=web.serve_forever, daemon=True).start()
    session.thread.start()
    try:
        assert b"Who are you?" in urlopen(base).read()
        urlopen(Request(base + "press/off", method="POST"))
        with pytest.raises(HTTPError):
            urlopen(Request(base + "press/explode", method="POST"))
        log, after, end = [], 0, monotonic() + 5
        while b"\x40\x36" not in tv.heard or "40 36" not in [entry["hex"] for entry in log]:
            news = json.load(urlopen(f"{base}log?after={after}"))
            log, after = log + news["log"], news["next"]
            assert monotonic() < end and news["error"] is None, log
        assert "I am made by LG" in [entry["text"] for entry in log]
    finally:
        session.running = False
        web.shutdown()
        web.server_close()


def test_a_tv_that_comes_later_gets_our_name():
    tv = FakeTv(deaf=5)
    log = talk(tv, Remote.turn_off, Remote.turn_off, met=False)
    assert [(e["hex"][:5], e["confirmed"]) for e in log] == [("40 36", False), ("40 36", True), ("4F 84", True), ("40 47", True)]


def test_text_for_the_screen():
    assert layout("hello  judges") == b"\x0c\n\n    HELLO JUDGES"
    assert layout("") == b"\x0c\n"
    assert layout("TRIPWIRE TURNS THIS TV OFF AND ON").count(b"\n") == 2
    for bad in ("caf\u00e9", "X" * 101):
        with pytest.raises(ValueError):
            layout(bad)

    shown = []
    session = Session(lambda log: Remote(FakeTv(), log=log), lambda text: shown.append(text) or True)
    web = server(session, ("127.0.0.1", 0))
    base = f"http://127.0.0.1:{web.server_port}/"
    threading.Thread(target=web.serve_forever, daemon=True).start()
    session.thread.start()
    try:
        urlopen(Request(base + "show", data=b"hello judges"))
        with pytest.raises(HTTPError):
            urlopen(Request(base + "show", data=b"X" * 101))
        end = monotonic() + 5
        while not any(entry.get("screen") for entry in session.entries):
            assert monotonic() < end and session.error is None
        assert shown == ["hello judges"]
        assert next(entry for entry in session.entries if entry.get("screen"))["text"] == "HELLO JUDGES"
    finally:
        session.running = False
        web.shutdown()
        web.server_close()
