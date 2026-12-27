"""tools/host/console.py with a real shell on a real terminal. A model stands for the UART wire and both its ends."""

import os
import pty
import urllib.error
import urllib.request
from collections import deque
from threading import Thread
from time import monotonic, sleep

import pytest

from host.console import PAGE, Console, Link, random_bytes
from host.demo_page import server
from host.partners import DATA, Uart


class Wire:
    """The chip and the partner UART. A byte crosses at once. The partner's FIFO holds 16 bytes, as the real one."""

    def __init__(self):
        self.at_linux, self.at_laptop, self.errors = deque(), deque(), 0
        self.running, self.uart, self.spoil, self.count = False, Uart(self), None, 0

    def connect(self, partner=None):
        self.running = False

    def load(self, image):
        self.running = True

    hold = connect

    def cross(self, byte, queue):
        self.count += 1
        if self.running:
            queue.append(byte ^ (self.count == self.spoil))

    def push(self, byte, tag):
        assert self.running and tag == DATA
        if len(self.at_linux) == 16:
            self.errors |= 0x20
        else:
            self.cross(byte, self.at_linux)
        return True

    def pop(self):
        return (DATA, self.at_laptop.popleft()) if self.at_laptop else None

    def read(self, offset):
        if offset == Uart.RX:
            return self.at_linux.popleft()
        status, self.errors = bool(self.at_linux) | 4 | self.errors, 0
        return status

    def write(self, offset, value):
        if offset == Uart.TX:
            self.cross(value, self.at_laptop)
        elif value & 2:
            self.at_linux.clear()


def shell():
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["PS1"] = "$ "
        os.execvp("sh", ["sh"])
    os.set_blocking(fd, False)
    return pid, fd


def wait(console, text, start=0, timeout=10):
    deadline = monotonic() + timeout
    while text not in bytes(console.screen.items[start:]):
        assert monotonic() < deadline and console.error is None, (bytes(console.screen.items), console.error)
        sleep(0.005)


@pytest.fixture
def console():
    console = Console(Wire(), shell)
    console.thread.start()
    wait(console, b"$ ")
    yield console
    console.close()


def test_a_command_goes_through_and_its_answer_comes_back(console):
    console.type("echo $((6*7))$((2*4))\r")
    wait(console, b"428")
    assert console.link.to_linux == len("echo $((6*7))$((2*4))\r")
    assert console.link.to_laptop == len(console.screen.items)


def test_long_output_arrives_whole(console):
    console.type("seq 1 3000; echo end$((1+1))\r")
    wait(console, b"end2")
    assert b"".join(b"%d\r\n" % n for n in range(1, 3001)) in bytes(console.screen.items)


def test_reset_stops_the_terminal_and_start_brings_it_back(console):
    console.orders.append("stop")
    while console.up:
        sleep(0.005)
    before = len(console.screen.items)
    console.type("echo lost\r")
    sleep(0.1)
    assert len(console.screen.items) == before
    console.orders.append("start")
    while not console.up:
        sleep(0.005)
    console.type("echo back$((1+1))\r")
    wait(console, b"back2", before)
    assert b"lost" not in bytes(console.screen.items)


def test_the_button_sends_random_bytes_and_the_shell_does_not_see_them(console):
    before = len(console.screen.items)
    console.orders.append("test")
    deadline = monotonic() + 10
    while "0 errors" not in console.note:
        assert monotonic() < deadline and console.error is None
        sleep(0.005)
    assert len(console.screen.items) == before
    console.type("echo ok$((1+1))\r")
    wait(console, b"ok2", before)


def test_a_new_login_starts_after_exit(console):
    first = console.pid
    before = len(console.screen.items)
    console.type("exit\r")
    deadline = monotonic() + 10
    while console.pid == first:
        assert monotonic() < deadline
        sleep(0.005)
    wait(console, b"$ ", before + len("exit\r\n"))


@pytest.mark.parametrize("spoil", [1, 777, 2000])
def test_one_wrong_bit_is_found(spoil):
    wire = Wire()
    link = Link(wire)
    link.start()
    random_bytes(link, 1000)
    wire.spoil = wire.count + spoil
    with pytest.raises(AssertionError, match="1 of 2000 bytes were wrong"):
        random_bytes(link, 1000)


def test_lost_bytes_are_found():
    wire = Wire()
    link = Link(wire)
    link.start()
    wire.running = False
    wire.push = lambda byte, tag: True
    with pytest.raises(AssertionError, match="0 and 0 of 1000 bytes arrived"):
        random_bytes(link, 1000, timeout=0.05)


def test_the_page_and_that_other_sites_cannot_type(console):
    web = server(PAGE, ("127.0.0.1", 0), console.news, {"type": console.type})
    Thread(target=web.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{web.server_port}/"
    try:
        assert b"TRIPWIRE" in urllib.request.urlopen(base).read()
        assert b'"up": true' in urllib.request.urlopen(base + "news?after=0").read()
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + "type", b"echo bad\r")
        request = urllib.request.Request(base + "type", b"echo web$((1+1))\r", {"X-Tripwire": "1"})
        urllib.request.urlopen(request).read()
        wait(console, b"web2")
        assert b"bad" not in bytes(console.screen.items)
    finally:
        web.shutdown()
        web.server_close()
