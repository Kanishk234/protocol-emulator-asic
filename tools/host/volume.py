"""A volume control that uses UART, I2C and SPI at once. TRIPWIRE runs it alone, with programs/volume_control.trw.

    sudo -E python3 -m host.volume BITFILE --test              # random keys as fast as they fit, no music needed
    sudo -E python3 -m host.volume BITFILE                      # a page with a volume bar at http://BOARD:8000

Music goes into the board's line-in jack and through the audio chip to the headphones. It never enters TRIPWIRE. A key
goes to TRIPWIRE over UART. TRIPWIRE works out the volume, writes it to the audio chip over I2C, reads it back, and hands
the value to the volume bar over SPI. This script only presses the keys, reads the bar's end of SPI, and checks both.

The UART and SPI partners are Xilinx blocks in the same FPGA. The audio chip is a real chip from another company.
"""

import argparse
import os
import threading
from collections import deque
from time import monotonic, sleep

from .audio_codec import CLOCK_CONTROL, AudioCodec
from .audio_sound import HEADPHONES, MAX_LEVEL, PLL
from .demo_page import Feed, server
from .selftest import build

# In this order. Line in goes straight to the output mixers, so neither the converters nor I2S are used.
SETTINGS = [
    (0x40F9, 0x7F), (0x40FA, 0x03),         # clocks for its inner parts
    (0x4029, 0x03),                         # output stage on
    (0x401C, 0x0D), (0x401E, 0x0D),         # left and right line in to the mixers, at 0 dB
]
LOWEST, STEP, BURST = 0x03, 8, 16           # as in the program; and the partner UART's FIFO


def register(level):
    return 57 + level << 2 | 3


class Remote:
    """Both partners of the running program, and what the volume must be."""

    def __init__(self, board, level=-30, limit=MAX_LEVEL, reads=40):
        if not -57 <= level <= limit <= 0:
            raise ValueError(f"the level must be from -57 to {limit} dB")
        self.board, self.start, self.limit, self.reads = board, register(level), register(limit), reads
        self.value, self.bar = self.start, self.start           # what the keys make of it, and what came over SPI
        self.keys = 0
        self.count = dict(uart=0, i2c=0, spi=0)
        self.rounds, self.shared = 0, 0                         # rounds, and those during which more keys arrived

    def open(self):
        codec = AudioCodec(self.board, 130, PLL)
        codec.clean_start(self.reads)
        codec.lock_time(codec.restart_pll(self.reads))
        codec.write(CLOCK_CONTROL, [0x0F])
        for number, value in [*SETTINGS, *((ear, self.start) for ear in HEADPHONES)]:
            codec.write(number, [value])
            codec.expect(f"{number:#06x}", codec.read(number), [value])
        sleep(0.001)                                            # the last STOP must leave the wires first
        self.board.connect("volume")
        self.board.load(build("volume_control", START=self.start, MAX=self.limit))
        self.board.uart.clear()

    def close(self):
        """Headphones off first, then the rest. Returns the volumes that the audio chip had, read with other firmware."""
        codec = AudioCodec(self.board, 130, PLL)
        found = [codec.read(ear)[0] for ear in HEADPHONES]
        for number, _ in [*((ear, 0) for ear in HEADPHONES), *reversed(SETTINGS)]:
            codec.write(number, [0])
        codec.empty_volumes()
        sleep(0.001)
        self.board.connect()
        return found

    def step(self, key):
        if key == ord("+"):
            self.value = min(self.limit, self.value + STEP)
        elif key == ord("-"):
            self.value = max(LOWEST, self.value - STEP)

    def press(self, keys, timeout=0.5):
        """Send up to 16 keys back to back. Returns after the bar has the volume that belongs to the last one."""
        assert 0 < len(keys) <= BURST
        spi, wanted, heard = self.board.spi, [], 0
        for key in keys:
            self.step(key)
            self.keys += 1
            wanted.append((self.keys & 0xFF, self.value))
        self.board.uart.send(keys)
        spi.select()
        try:
            deadline, done = monotonic() + timeout, 0
            while done < len(wanted):
                token = self.board.pop()
                if token is None:
                    if monotonic() > deadline:
                        raise AssertionError(f"{heard} of {len(keys)} keys arrived, and {done} reached the bar")
                    continue
                word = token[1]
                if word >> 8 == 0:
                    if heard == len(keys) or word != keys[heard]:
                        raise AssertionError(f"UART: a wrong key arrived: {word:#04x}")
                    heard += 1
                    self.count["uart"] += 1
                elif word >> 8 == 0x80:                         # its round is over, and the SPI word waits
                    number, value = spi.clock(b"\0\0")
                    self.count["spi"] += 2
                    self.count["i2c"] += 11                     # 5 bytes written, then 3 + 1 to ask and 2 read
                    place = next((i for i in range(done, len(wanted)) if wanted[i][0] == number), None)
                    if number != word & 0xFF or place is None or wanted[place][1] != value:
                        raise AssertionError(f"SPI: got key {number} and volume {value:#04x}, expected one of "
                                             f"{[(n, hex(v)) for n, v in wanted[done:]]}")
                    self.rounds += 1
                    self.shared += heard > place + 1            # keys that arrived after this round had begun
                    done, self.bar = place + 1, value
                elif word >> 12 == 4:
                    raise AssertionError(f"I2C: the audio chip did not confirm the volume (wrong bits {word & 0xFF:#04x})")
                else:
                    raise AssertionError(f"TRIPWIRE reported {word:#06x}")
        finally:
            spi.release()
        if heard != len(keys):
            raise AssertionError(f"UART: {heard} of {len(keys)} keys arrived")


def random_keys(remote, count=1000, letters=b"+-abcxyz", hurry=lambda: None):
    """`count` random keys in bursts. Returns the seconds it took."""
    start, left = monotonic(), count
    while left:
        size = min(left, BURST)
        remote.press(bytes(letters[byte % len(letters)] for byte in os.urandom(size)))
        left -= size
        hurry()
    return monotonic() - start


def test(board, count=20000, level=-57, reads=40):
    """No sound: line in stays at the lowest volumes unless something is plugged in. At the end other firmware checks."""
    remote = Remote(board, level, -40, reads)
    remote.open()
    try:
        seconds = random_keys(remote, count)
        flags = board.unit_flags()
        if any(flags):
            raise AssertionError(f"pin unit flags {flags}")
    finally:
        found = remote.close()
    if found != [remote.value] * 2:
        raise AssertionError(f"the audio chip had the volumes {found}, expected {remote.value}")
    return (f"volume control: {count} random keys in {seconds:.1f} s. UART {remote.count['uart']}, I2C "
            f"{remote.count['i2c']} and SPI {remote.count['spi']} bytes, 0 errors. In {remote.shared} of "
            f"{remote.rounds} rounds, more keys arrived while I2C and SPI worked")


class Control:
    """The page's side: one thread presses the keys that the page asks for."""

    def __init__(self, remote):
        self.remote, self.keys, self.tests, self.running = remote, deque(maxlen=64), 0, True
        self.feed, self.note, self.error = Feed(), "", None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def type(self, text):
        self.keys.extend(text.encode("ascii", "ignore"))

    def test(self, _):
        self.tests = 1

    def run(self):
        remote = self.remote
        try:
            remote.open()
            self.feed.add(0)
            while self.running:
                if self.tests:
                    self.note = "Sending 1,000 random letters"
                    seconds = random_keys(remote, 1000, b"abcdefghijklmnopqrstuvwxyz", lambda: self.feed.add(0))
                    self.note, self.tests = f"1,000 random letters in {seconds:.2f} s, 0 errors", 0
                elif self.keys:
                    remote.press(bytes(self.keys.popleft() for _ in range(min(len(self.keys), BURST))))
                else:
                    sleep(0.002)
                    continue
                self.feed.add(0)
        except Exception as error:
            self.error = f"Stopped: {error}"
            self.feed.add(0)
            raise
        finally:
            remote.close()

    def news(self, after):
        seen, remote = self.feed.after(after), self.remote
        return dict(next=after + len(seen), **remote.count, level=(remote.bar >> 2) - 57, ready=bool(self.feed.items),
                    part=(remote.bar - LOWEST) / (remote.limit - LOWEST), note=self.note, error=self.error)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TRIPWIRE volume control</title><style>
  * { box-sizing: border-box }
  body { margin: 0; height: 100vh; display: flex; font: 2.6vh "Segoe UI", system-ui, sans-serif; color: #111; background: #fff }
  main { width: 32%; background: #f2f2f0; padding: 0 3vw; display: flex; flex-direction: column; justify-content: center; gap: 4vh }
  h1 { margin: 0; font-size: 5vh } p { margin: .5vh 0 0; color: #555 }
  .row { display: flex; gap: 1.2vw; height: 17vh }
  button { flex: 1; font: 600 2.9vh "Segoe UI", system-ui, sans-serif; border: 0; border-radius: 2.4vh; background: #fff; color: #111;
           box-shadow: 0 1px 4px #0003; cursor: pointer }
  .row button { font-size: 8vh; line-height: 1 } #test { flex: none; height: 11vh }
  button:hover { background: #fafafa } button.down { background: #111; color: #fff }
  #note { min-height: 7vh }
  section { flex: 1; padding: 5vh 5vw; display: flex; flex-direction: column; justify-content: space-between; min-width: 0 }
  #state { font-weight: 600 } #state::before { content: ""; display: inline-block; width: 1.7vh; height: 1.7vh; margin-right: 1.4vh;
           border-radius: 50%; background: #bbb } #state.ok::before { background: #1a9a3c } #state.bad::before { background: #c22 }
  #level { font-size: 15vh; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1.1 }
  #level small { font-size: 5vh; font-weight: 400; color: #666 }
  #bar { height: 11vh; border-radius: 5.5vh; background: #ebebe8; overflow: hidden }
  #fill { height: 100%; width: 0; background: #111; border-radius: 5.5vh; transition: width .15s ease-out }
  .counts { display: flex; gap: 2vw } .counts div { flex: 1; border-top: 3px solid #111; padding-top: 1.6vh }
  .counts b { display: block; font-size: 6vh; font-variant-numeric: tabular-nums } .counts span { color: #555 }
</style></head><body>
<main><div><h1>TRIPWIRE</h1><p>Volume control</p></div>
  <div class="row"><button data-key="-" aria-label="Quieter">&minus;</button><button data-key="+" aria-label="Louder">+</button></div>
  <button id="test">Send 1,000 letters</button><div id="note" role="status"></div></main>
<section><div id="state">Connecting</div>
  <div><div id="level">&nbsp;</div><div id="bar"><div id="fill"></div></div></div>
  <div class="counts"><div>UART<b id="uart">0</b><span>bytes from the keys</span></div>
    <div>I2C<b id="i2c">0</b><span>bytes with the audio chip</span></div>
    <div>SPI<b id="spi">0</b><span>bytes to this bar</span></div></div></section>
<script>
const at = id => document.getElementById(id);
const post = (name, text = "") => fetch(name, { method: "POST", body: text, headers: { "X-Tripwire": "1" } }).catch(() => 0);
let keys = "", sending = false;
async function type(more) {                                 // one request at a time, so the keys stay in order
  keys += more;
  if (sending) return;
  sending = true;
  while (keys) { const now = keys.slice(0, 16); keys = keys.slice(16); await post("type", now) }
  sending = false;
}
const button = key => document.querySelector(`[data-key="${key}"]`);
document.querySelectorAll("[data-key]").forEach(b => b.onclick = () => { type(b.dataset.key); b.blur() });
at("test").onclick = () => { post("test"); at("test").blur() };
onkeydown = event => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.key.length > 1) return;
  const key = event.key === "=" ? "+" : event.key;          // so that + works without Shift
  if (key > "~") return;
  type(key);
  button(key === "+" || key === "-" ? key : "+").classList.toggle("down", key === "+" || key === "-");
};
onkeyup = () => document.querySelectorAll(".down").forEach(b => b.classList.remove("down"));
async function listen() {
  let next = 0;
  for (;;) try {
    const news = await (await fetch("news?after=" + next)).json();
    next = news.next;
    at("state").textContent = news.error || (news.ready ? "Audio chip connected" : "Connecting");
    at("state").className = news.error ? "bad" : news.ready ? "ok" : "";
    at("level").innerHTML = `${String(news.level).replace("-", "\\u2212")} <small>dB</small>`;
    at("fill").style.width = 100 * news.part + "%";
    for (const name of ["uart", "i2c", "spi"]) at(name).textContent = news[name].toLocaleString();
    at("note").textContent = news.note;
  } catch { at("state").textContent = "The board does not answer"; at("state").className = "bad";
            await new Promise(done => setTimeout(done, 1000)); next = 0 }
}
listen();
</script></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bitfile")
    parser.add_argument("--test", action="store_true", help="random keys, without a page")
    parser.add_argument("--keys", type=int, default=20000)
    parser.add_argument("--level", type=int, default=-40, help="dB at the start")
    parser.add_argument("--off-ears", action="store_true", help="allow up to 0 dB: only for headphones on a table")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    from .pynq_z2 import open_board
    board = open_board(args.bitfile)
    if args.test:
        print(test(board, args.keys), flush=True)
        return
    control = Control(Remote(board, args.level, 0 if args.off_ears else MAX_LEVEL))
    control.thread.start()
    web = server(PAGE, ("", args.port), control.news, dict(type=control.type, test=control.test))
    print(f"READY: open http://192.168.2.99:{args.port} (or the board's other address)", flush=True)
    try:
        web.serve_forever()
    finally:
        control.running = False
        control.thread.join(3)


if __name__ == "__main__":
    main()
