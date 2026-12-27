"""Log in to the board's Linux through TRIPWIRE's UART, from a page in a browser.

    sudo -E python3 -m host.console BITFILE                     # then open http://BOARD:8000

Each letter you type goes over the host link to TRIPWIRE, which sends it as a UART frame at 115200 baud. A second UART in
the FPGA, a Xilinx block, receives it. This script passes it on to a real `login`, and what Linux prints takes the same
way back. The UART wire stays inside the FPGA. The page has no other way to reach the shell, so it stops when TRIPWIRE
is held in reset. A button also sends 10,000 random bytes each way and compares every one.

The page asks for the Linux password, but the connection is plain HTTP: use it on the direct cable to the board only.
"""

import argparse
import base64
import fcntl
import os
import pty
import struct
import termios
import threading
from collections import deque
from time import monotonic, sleep

from .demo_page import Feed, server
from .partners import DATA
from .selftest import build

BAUD, COLUMNS, ROWS = 115200, 80, 24
TEST_BYTES = 10_000


def login():
    """Start `login` on a new terminal. Returns the process and the file descriptor of our end."""
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["TERM"] = "dumb"                             # no colours or cursor movement: the page shows plain text
        os.execvp("login", ["login"])
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLUMNS, 0, 0))
    os.set_blocking(fd, False)
    return pid, fd


class Link:
    """Both ends of the UART wire: TRIPWIRE on the host link, and the partner UART. Neither end may overrun."""

    def __init__(self, board):
        self.board, self.uart = board, board.uart
        self.to_linux, self.to_laptop = 0, 0                    # bytes that arrived
        self.flying = 0                                         # bytes on their way to the partner's 16-byte FIFO

    def start(self):
        self.board.connect("uart")
        self.board.load(build("uart", BAUD=BAUD))
        sleep(0.001)                                            # the line was low in reset: let that frame end
        self.uart.clear()
        self.flying = 0

    def type(self, data):
        """Send bytes from the laptop's end. Returns how many were taken."""
        room = min(len(data), self.uart.DEPTH - self.flying)
        taken = 0
        while taken < room and self.board.push(data[taken], DATA):
            taken += 1
        self.flying += taken
        return taken

    def status(self):
        """The partner's status. Reading it clears its error bits, so every read must look at them."""
        status = self.uart.regs.read(self.uart.STATUS)
        if status & 0x60:
            raise AssertionError(f"the partner UART saw {'a wrong frame' if status & 0x40 else 'an overrun'}")
        return status

    def print(self, data):
        """Send bytes from Linux's end, if its FIFO is empty. Returns how many were taken."""
        if not data or not self.status() & 4:
            return 0
        block = data[:self.uart.DEPTH]
        self.uart.send(block)
        return len(block)

    def typed(self):
        """What arrived at Linux's end."""
        got = b""
        while self.status() & 1:
            got += bytes([self.uart.regs.read(self.uart.RX) & 0xFF])
        if len(got) > self.flying:
            raise AssertionError(f"UART: {len(got)} bytes arrived, but only {self.flying} were sent")
        self.flying -= len(got)
        self.to_linux += len(got)
        return got

    def printed(self):
        """What arrived at the laptop's end."""
        got = bytearray()
        while len(got) < 256 and (token := self.board.pop()) is not None:
            tag, value = token
            if tag != DATA:
                raise AssertionError(f"TRIPWIRE received a wrong UART frame: {value:#05x}")
            got.append(value)
        self.to_laptop += len(got)
        return bytes(got)


def random_bytes(link, count=TEST_BYTES, timeout=1.0):
    """`count` random bytes each way at once. Returns the seconds it took. Every byte must arrive, right and in order."""
    down, up = os.urandom(count), os.urandom(count)
    sent_down = sent_up = 0
    got_down, got_up = bytearray(), bytearray()
    start = last = monotonic()
    while len(got_down) < count or len(got_up) < count:
        sent_down += link.type(down[sent_down:sent_down + 16])
        sent_up += link.print(up[sent_up:sent_up + 16])
        new_down, new_up = link.typed(), link.printed()
        got_down += new_down
        got_up += new_up
        if new_down or new_up:
            last = monotonic()
        elif monotonic() - last > timeout:
            raise AssertionError(f"UART: {len(got_down)} and {len(got_up)} of {count} bytes arrived")
    seconds = last - start
    wrong = sum(a != b for a, b in zip(down + up, got_down + got_up))
    if wrong or len(got_down) != count or len(got_up) != count:
        raise AssertionError(f"UART: {wrong} of {2 * count} bytes were wrong")
    return seconds


class Console:
    """One thread moves all bytes. The page only adds to `keys` and `orders`."""

    def __init__(self, board, start_login=login):
        self.link, self.start_login = Link(board), start_login
        self.screen, self.keys, self.orders = Feed(), deque(), deque()
        self.up, self.note, self.error, self.running = False, "", None, True
        self.pid = self.fd = None
        self.waiting = bytearray()                              # printed by Linux, not yet on the wire
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def type(self, text):
        with self.lock:
            if self.up and len(self.keys) < 4000:               # nothing is kept for later while the chip is stopped
                self.keys.extend(text.encode())

    def show(self, data):
        self.screen.add(*data)

    def order(self, name):
        if name == "test":
            self.test()
        elif name == "stop" and self.up:
            self.up = False
            self.link.board.hold()
            with self.lock:
                self.keys.clear()
            self.note = "TRIPWIRE is held in reset. The terminal is dead."
        elif name == "start" and not self.up:
            self.link.start()
            self.up, self.note = True, ""

    def test(self):
        if not self.up:
            self.note = "Start TRIPWIRE first."
            return
        self.settle()
        self.note = f"Sending {TEST_BYTES:,} random bytes each way"
        seconds = random_bytes(self.link)
        self.note = f"{TEST_BYTES:,} random bytes each way in {seconds:.2f} s, 0 errors"

    def settle(self, quiet=0.05):
        """Let bytes that are on the wire arrive before the test uses it."""
        last = monotonic()
        while monotonic() - last < quiet:
            typed, printed = self.link.typed(), self.link.printed()
            if typed:
                self.write(typed)
            self.show(printed)
            if typed or printed:
                last = monotonic()

    def write(self, data):
        try:
            os.write(self.fd, data)
        except OSError:                                         # login has just ended: step() starts a new one
            pass

    def read(self):
        """What Linux printed. Starts a new login when the last one has ended."""
        try:
            return os.read(self.fd, 1024)
        except BlockingIOError:
            return b""
        except OSError:
            os.close(self.fd)
            os.waitpid(self.pid, 0)
            self.pid, self.fd = self.start_login()
            return b""

    def step(self):
        """Move what can move. Returns True if anything did."""
        while self.orders:
            self.order(self.orders.popleft())
        if not self.up:
            return False
        moved = False
        with self.lock:
            if self.keys:
                taken = self.link.type(bytes(list(self.keys)[:16]))
                for _ in range(taken):
                    self.keys.popleft()
                moved = taken > 0
        if len(self.waiting) < 1024:
            self.waiting += self.read()
        if self.waiting:
            taken = self.link.print(bytes(self.waiting[:16]))
            del self.waiting[:taken]
            moved |= taken > 0
        typed, printed = self.link.typed(), self.link.printed()
        if typed:
            self.write(typed)
        if printed:
            self.show(printed)
        return bool(moved or typed or printed)

    def run(self):
        try:
            self.pid, self.fd = self.start_login()
            self.order("start")
            while self.running:
                if not self.step():
                    sleep(0.002)
        except Exception as error:
            self.up, self.error = False, f"Stopped: {error}"
            raise

    def close(self):
        """Hang up, which ends the login and its shell, and free the board."""
        self.running = False
        if self.thread.is_alive():
            self.thread.join(5)
        if self.fd is not None:
            os.close(self.fd)
        self.link.board.connect()

    def news(self, after):
        data = bytes(self.screen.after(after, 0.5))
        return dict(data=base64.b64encode(data).decode(), next=after + len(data), up=self.up, note=self.note,
                    error=self.error, to_linux=self.link.to_linux, to_laptop=self.link.to_laptop)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TRIPWIRE terminal over UART</title><style>
  * { box-sizing: border-box }
  body { margin: 0; height: 100vh; display: flex; font: 2.6vh "Segoe UI", system-ui, sans-serif; color: #111; background: #fff }
  main { width: 30%; background: #f2f2f0; padding: 0 2.5vw; display: flex; flex-direction: column; justify-content: center; gap: 3.4vh }
  h1 { margin: 0; font-size: 5vh } p { margin: .5vh 0 0; color: #555 }
  button { width: 100%; height: 11vh; font: 600 2.9vh "Segoe UI", system-ui, sans-serif; border: 0; border-radius: 2.4vh;
           background: #fff; color: #111; box-shadow: 0 1px 4px #0003; cursor: pointer }
  button:hover { background: #fafafa }
  dl { margin: 0; display: grid; grid-template-columns: 1fr auto; gap: .8vh 1vw } dt { color: #555 }
  dd { margin: 0; font-weight: 600; font-variant-numeric: tabular-nums; text-align: right }
  #note { min-height: 10vh; color: #111 }
  section { flex: 1; padding: 4vh 2.5vw; display: flex; flex-direction: column; gap: 2vh; min-width: 0 }
  #state { font-weight: 600 } #state::before { content: ""; display: inline-block; width: 1.7vh; height: 1.7vh; margin-right: 1.4vh;
           border-radius: 50%; background: #c22 } #state.ok::before { background: #1a9a3c }
  #screen { flex: 1; margin: 0; padding: 2.4vh 1.6vw; border: 2px solid #ddd; border-radius: 2vh; overflow-y: auto; outline: 0;
            font: 2.4vh/1.4 Consolas, "DejaVu Sans Mono", monospace; white-space: pre-wrap; overflow-wrap: anywhere;
            transition: opacity .4s, background .4s }
  #screen:focus { border-color: #111 } #screen.dead { opacity: .45; background: #eee }
  #screen::after { content: ""; display: inline-block; width: 1.2vh; height: 2.4vh; background: #111; vertical-align: text-bottom }
</style></head><body>
<main><div><h1>TRIPWIRE</h1><p>A Linux terminal over UART</p></div>
  <dl><dt>To Linux</dt><dd id="down">0</dd><dt>To the laptop</dt><dd id="up">0</dd></dl>
  <button id="power">Hold in reset</button><button id="test">Test 10,000 bytes</button>
  <div id="note" role="status"></div></main>
<section><div id="state">Connecting</div><pre id="screen" tabindex="0" aria-label="Terminal"></pre></section>
<script>
const at = id => document.getElementById(id), screen_ = at("screen");
const post = (name, text = "") => fetch(name, { method: "POST", body: text, headers: { "X-Tripwire": "1" } }).catch(() => 0);
let up = false, text = "", keys = "", sending = false;
at("power").onclick = () => { post(up ? "stop" : "start"); screen_.focus() };
at("test").onclick = () => { post("test"); screen_.focus() };
async function type(more) {                                 // one request at a time, so the letters stay in order
  keys += more;
  if (sending) return;
  sending = true;
  while (keys) { const now = keys.slice(0, 500); keys = keys.slice(500); await post("type", now) }
  sending = false;
}
const special = { Enter: "\\r", Backspace: "\\x7f", Tab: "\\t", Escape: "\\x1b", ArrowUp: "\\x1b[A", ArrowDown: "\\x1b[B" };
screen_.onkeydown = event => {
  if (event.metaKey || event.altKey || event.ctrlKey && (event.key.length > 1 || "vV".includes(event.key))) return;
  let key = special[event.key] || (event.key.length === 1 ? event.key : "");
  if (event.ctrlKey) {
    if (event.key === "c" && String(getSelection())) return;    // copy
    key = /^[a-z]$/i.test(event.key) ? String.fromCharCode(event.key.toUpperCase().charCodeAt(0) - 64) : "";
  }
  if (key) { event.preventDefault(); type(key) }
};
screen_.onpaste = event => { event.preventDefault(); type(event.clipboardData.getData("text").replace(/\\r?\\n/g, "\\r")) };
let decoder = new TextDecoder(), column = null;
function show(bytes) {                                      // a very simple terminal: text, new line, return and backspace
  for (const c of decoder.decode(bytes, { stream: true }).replace(/\\x1b\\[[0-9;?]*[A-Za-z]/g, "")) {
    const line = text.lastIndexOf("\\n") + 1;
    if (c === "\\n") { text += c; column = null }
    else if (c === "\\r") column = 0;
    else if (c === "\\b") column = Math.max(0, (column ?? text.length - line) - 1);
    else if (c >= " " || c === "\\t") {
      if (column === null || line + column >= text.length) { text += c; column = null }
      else { text = text.slice(0, line + column) + c + text.slice(line + column + 1); column++ }
    }
  }
  text = text.slice(-20000);
  const line = text.lastIndexOf("\\n") + 1;
  screen_.textContent = column === null ? text : text.slice(0, line + column) + text.slice(line + column).trimEnd();
  screen_.scrollTop = screen_.scrollHeight;
}
async function listen() {
  let next = 0;
  for (;;) try {
    const news = await (await fetch("news?after=" + next)).json();
    next = news.next; up = news.up;
    if (news.data) show(Uint8Array.from(atob(news.data), c => c.charCodeAt(0)));
    at("state").textContent = news.error || (up ? "TRIPWIRE is running" : "TRIPWIRE is held in reset");
    at("state").className = up ? "ok" : "";
    screen_.classList.toggle("dead", !up);
    at("power").textContent = up ? "Hold in reset" : "Start again";
    at("note").textContent = news.note;
    at("down").textContent = news.to_linux.toLocaleString() + " bytes";
    at("up").textContent = news.to_laptop.toLocaleString() + " bytes";
  } catch { up = false; at("state").textContent = "The board does not answer"; at("state").className = "";
            await new Promise(done => setTimeout(done, 1000)); next = 0; text = ""; column = null }
}
listen(); screen_.focus();
</script></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bitfile")
    parser.add_argument("--test", action="store_true", help="only the random bytes, without a terminal")
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    from .pynq_z2 import open_board
    board = open_board(args.bitfile)
    if args.test:
        link = Link(board)
        link.start()
        for _ in range(args.rounds):
            seconds = random_bytes(link)
            print(f"UART: {TEST_BYTES} random bytes each way in {seconds:.2f} s, 0 errors", flush=True)
        board.connect()
        return
    console = Console(board)
    console.thread.start()
    actions = {name: lambda _, name=name: console.orders.append(name) for name in ("start", "stop", "test")}
    web = server(PAGE, ("", args.port), console.news, {**actions, "type": console.type})
    print(f"READY: open http://192.168.2.99:{args.port} (or the board's other address)", flush=True)
    try:
        web.serve_forever()
    finally:
        console.close()


if __name__ == "__main__":
    main()
