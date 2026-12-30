"""A volume control that is also a monitor: UART, SPI and I2C at once, two of them with real devices.

    sudo -E python3 -m host.volume_monitor BITFILE --test       # random keys, no music and no PC needed
    sudo -E python3 -m host.volume_monitor BITFILE              # a page with buttons at http://BOARD:8000

TRIPWIRE runs programs/volume_monitor.trw. A key arrives over UART. TRIPWIRE works out the volume, sends it to the board's
audio chip over SPI, and writes it into the name of a monitor. A PC with an HDMI cable to the board's HDMI INPUT reads
that name over I2C. It only does so when a monitor is plugged in, so after the last key this script unplugs the
monitor and plugs it in again (the hot plug wire), and sends letters that change nothing while the PC reads.

Music goes into the line-in jack and through the audio chip to the headphones. It never enters TRIPWIRE. The UART partner
is a Xilinx block in the same FPGA. The audio chip stays with SPI until the board is switched off and on.
"""

import argparse
import os
import threading
from collections import deque
from time import monotonic, sleep

from .audio_sound import HEADPHONES, MAX_LEVEL
from .audio_spi import SpiCodec
from .demo_page import Feed, server
from .edid import edid, volume_name
from .selftest import build
from .volume import BURST, SETTINGS, STEP, register

LOWEST, ADDRESS = 0x07, 0x50                # as in the program
QUIET, UNPLUGGED, READING = 1.0, 0.5, 8.0   # seconds: after the last key, without a monitor, and for the PC to read


class Remote:
    """The keys, and what TRIPWIRE must make of them."""

    def __init__(self, board, level=-30, limit=MAX_LEVEL, reads=400):
        if not -56 <= level <= limit <= 0:
            raise ValueError(f"the level must be from -56 to {limit} dB")
        self.board, self.value, self.limit, self.reads = board, register(level), register(limit), reads
        self.count = dict(uart=0, spi=0, i2c=0)                 # letters in, messages to the audio chip, reads by the PC
        self.waiting = deque()                                  # reports that must still come

    def open(self, partner="monitor_volume"):
        if partner == "monitor_volume":
            codec = SpiCodec(self.board)
            codec.start(self.reads)
            for number, value in [*SETTINGS, *((ear, self.value) for ear in HEADPHONES)]:
                codec.set(number, value)
        self.board.connect(partner)
        self.board.uart.clear()
        self.board.load(build("volume_monitor", START=self.value, MAX=self.limit))
        self.waiting.append(0x8000 | self.value)
        self.settle()

    def close(self):
        """Headphones off first, then the rest. Returns the volumes that the audio chip had, read with other firmware."""
        codec = SpiCodec(self.board)
        found = [codec.read(ear)[0] for ear in HEADPHONES]
        for number, _ in [*((ear, 0) for ear in HEADPHONES), *reversed(SETTINGS)]:
            codec.write(number, [0])
        codec.empty_volumes()
        self.board.connect()
        return found

    def name(self):
        return volume_name(self.value >> 3)

    def send(self, keys):
        """Up to 16 keys, back to back."""
        assert 0 < len(keys) <= BURST
        for key in keys:
            if key == ord("+") and self.value + STEP <= self.limit:
                self.value += STEP
            elif key == ord("-") and self.value - STEP >= LOWEST:
                self.value -= STEP
            self.waiting += [key, 0x8000 | self.value]
        self.board.uart.send(keys)

    def poll(self):
        """Look at one report. False if there is none."""
        token = self.board.pop()
        if token is None:
            return False
        word = token[1]
        if word == 0x1000:
            self.count["i2c"] += 1
            return True
        wanted = self.waiting.popleft() if self.waiting else None
        if word != wanted:
            raise AssertionError(f"TRIPWIRE reported {word:#06x}, expected {'nothing' if wanted is None else hex(wanted)}")
        if word >> 15:
            self.count["spi"] += 2                              # one message for each ear
        else:
            self.count["uart"] += 1
        return True

    def settle(self, timeout=0.5):
        deadline = monotonic() + timeout
        while self.waiting:
            if not self.poll() and monotonic() > deadline:
                raise AssertionError(f"{len(self.waiting)} reports did not come, first {self.waiting[0]:#06x}")

    def press(self, keys):
        self.send(keys)
        self.settle()

    def replug(self, hurry=lambda: None):
        """Let the PC find a new monitor, and keep UART and SPI busy while it reads. True if it read everything."""
        self.board.plug_monitor(False)
        sleep(UNPLUGGED)
        before = self.count["i2c"]
        self.board.plug_monitor()
        deadline = monotonic() + READING
        while self.count["i2c"] == before and monotonic() < deadline:
            self.press(b"tripwire" * 2)
            hurry()
        return self.count["i2c"] > before


def random_keys(remote, count, letters=b"+-+-abcxyz"):
    while count:
        size = min(count, BURST)
        remote.press(bytes(letters[byte % len(letters)] for byte in os.urandom(size)))
        count -= size


def test(board, count=20000, rounds=200, reads=400):
    """First the board's own I2C controller is the PC, then the audio chip gets the volumes. Nothing to hear."""
    remote = Remote(board, -30, -20, reads)
    remote.open("uart+i2c")
    for _ in range(rounds):
        random_keys(remote, 16)
        want, got = edid(remote.name(), "TRIPWIRE"), []
        for pointer in range(64, 128, 16):                      # the half with the name and the checksum
            remote.send(b"abcdefghijklmnop")
            got += board.i2c.read(ADDRESS, pointer, 16)
            remote.settle()
        if got != want[64:]:
            raise AssertionError(f"I2C: read {bytes(got)}, expected {bytes(want[64:])}")
    deadline = monotonic() + 0.1
    while remote.count["i2c"] < rounds and monotonic() < deadline:
        remote.poll()                                           # the report of the last read comes after the letters
    letters = remote.count["uart"]
    if remote.count["i2c"] != rounds:
        raise AssertionError(f"{remote.count['i2c']} reports of {rounds} reads")
    remote = Remote(board, -40, -30, reads)
    remote.open()
    try:
        random_keys(remote, count)
        flags = board.unit_flags()
        if any(flags):
            raise AssertionError(f"pin unit flags {flags}")
    finally:
        found = remote.close()
    if found != [remote.value] * 2:
        raise AssertionError(f"the audio chip had the volumes {found}, expected {remote.value}")
    return (f"volume monitor: {rounds * 64} bytes of the monitor's description read over I2C while {letters} letters arrived, "
            f"then {count} letters and {remote.count['spi']} SPI messages to the audio chip, 0 errors")


class Control:
    """The page's side: one thread presses the keys that the page asks for."""

    def __init__(self, remote):
        self.remote, self.keys, self.running = remote, deque(maxlen=64), True
        self.feed, self.note, self.error = Feed(), "", None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def type(self, text):
        self.keys.extend(text.encode("ascii", "ignore"))

    def show(self):
        remote, name = self.remote, self.remote.name()
        self.note = "The laptop looks for the monitor"
        self.feed.add(0)
        self.note = f"The laptop has read {name}" if remote.replug(lambda: self.feed.add(0)) else "No laptop has read the name"
        self.feed.add(0)

    def run(self):
        remote = self.remote
        try:
            remote.open()
            self.feed.add(0)
            due = monotonic()                                   # when the PC should see the name, or None
            while self.running:
                if self.keys:
                    remote.press(bytes(self.keys.popleft() for _ in range(min(len(self.keys), BURST))))
                    due = monotonic() + QUIET
                elif due is not None and monotonic() >= due:
                    due = None
                    self.show()
                    continue
                elif not remote.poll():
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
        return dict(next=after + len(seen), **remote.count, name=remote.name(), ready=bool(self.feed.items),
                    part=(remote.value - LOWEST) / (remote.limit - LOWEST), note=self.note, error=self.error)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TRIPWIRE volume</title><style>
  * { box-sizing: border-box }
  body { margin: 0; height: 100vh; display: flex; font: 2.6vh "Segoe UI", system-ui, sans-serif; color: #111; background: #fff }
  main { width: 32%; background: #f2f2f0; padding: 0 3vw; display: flex; flex-direction: column; justify-content: center; gap: 4vh }
  h1 { margin: 0; font-size: 5vh } p { margin: .5vh 0 0; color: #555 }
  .row { display: flex; gap: 1.2vw; height: 17vh }
  button { flex: 1; font: 600 8vh/1 "Segoe UI", system-ui, sans-serif; border: 0; border-radius: 2.4vh; background: #fff;
           color: #111; box-shadow: 0 1px 4px #0003; cursor: pointer }
  button:hover { background: #fafafa } button.down { background: #111; color: #fff }
  #note { min-height: 7vh }
  section { flex: 1; padding: 5vh 5vw; display: flex; flex-direction: column; justify-content: space-between; min-width: 0 }
  #state { font-weight: 600 } #state::before { content: ""; display: inline-block; width: 1.7vh; height: 1.7vh; margin-right: 1.4vh;
           border-radius: 50%; background: #bbb } #state.ok::before { background: #1a9a3c } #state.bad::before { background: #c22 }
  #name { font-size: 11vh; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1.4 }
  #bar { height: 11vh; border-radius: 5.5vh; background: #ebebe8; overflow: hidden }
  #fill { height: 100%; width: 0; background: #111; border-radius: 5.5vh; transition: width .15s ease-out }
  .counts { display: flex; gap: 2vw } .counts div { flex: 1; border-top: 3px solid #111; padding-top: 1.6vh }
  .counts b { display: block; font-size: 6vh; font-variant-numeric: tabular-nums } .counts span { color: #555 }
</style></head><body>
<main><div><h1>TRIPWIRE</h1><p>Volume control and monitor</p></div>
  <div class="row"><button data-key="-" aria-label="Quieter">&minus;</button><button data-key="+" aria-label="Louder">+</button></div>
  <div id="note" role="status"></div></main>
<section><div id="state">Connecting</div>
  <div><div id="name">&nbsp;</div><div id="bar"><div id="fill"></div></div></div>
  <div class="counts"><div>UART<b id="uart">0</b><span>letters in</span></div>
    <div>SPI<b id="spi">0</b><span>messages to the audio chip</span></div>
    <div>I2C<b id="i2c">0</b><span>reads by the laptop</span></div></div></section>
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
onkeydown = event => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  const key = event.key === "=" ? "+" : event.key;          // so that + works without Shift
  if (key !== "+" && key !== "-") return;
  type(key);
  button(key).classList.add("down");
};
onkeyup = () => document.querySelectorAll(".down").forEach(b => b.classList.remove("down"));
async function listen() {
  let next = 0;
  for (;;) try {
    const news = await (await fetch("news?after=" + next)).json();
    next = news.next;
    at("state").textContent = news.error || (news.ready ? "Audio chip connected over SPI" : "Connecting");
    at("state").className = news.error ? "bad" : news.ready ? "ok" : "";
    at("name").textContent = news.name;
    at("fill").style.width = 100 * news.part + "%";
    for (const name of ["uart", "spi", "i2c"]) at(name).textContent = news[name].toLocaleString();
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
    parser.add_argument("--level", type=int, default=-40, help="dB at the start")
    parser.add_argument("--off-ears", action="store_true", help="allow up to 0 dB: only for headphones on a table")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    from .pynq_z2 import open_board
    board = open_board(args.bitfile)
    if args.test:
        print(test(board), flush=True)
        return
    control = Control(Remote(board, args.level, 0 if args.off_ears else MAX_LEVEL))
    control.thread.start()
    web = server(PAGE, ("", args.port), control.news, dict(type=control.type))
    print(f"READY: open http://192.168.2.99:{args.port} (or the board's other address)", flush=True)
    try:
        web.serve_forever()
    finally:
        control.running = False
        control.thread.join(8)


if __name__ == "__main__":
    main()
