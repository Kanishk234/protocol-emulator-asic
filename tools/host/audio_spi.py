"""The board's audio chip over SPI, also while music plays. TRIPWIRE runs the shipped spi_controller, then spi_i2s.

    sudo -E python3 -m host.audio_spi BITFILE --test            # settings and random bytes, no sound
    sudo -E python3 -m host.audio_spi BITFILE song.wav          # a page with buttons at http://BOARD:8000

An SPI message is a first byte (0 to write, 1 to read), a 16-bit register and its values, as in the Linux driver
(sound/soc/codecs/adau1761-spi.c). The audio chip changes from I2C to SPI after three pulses on its select wire. Only a
power cycle brings I2C back: switch the board off and on before the I2C tests. Here the audio chip makes the sound
clocks, so TRIPWIRE needs one pin unit for the sound and has three left for SPI.
"""

import argparse
import threading
from collections import deque
from time import monotonic, sleep

from . import audio_codec
from .audio_codec import CLOCK_CONTROL, PLL_CONTROL, PLL_ON, START_VALUES, VOLUMES, AudioCodec
from .audio_sound import FULL_LOUD, HEADPHONES, MAX_LEVEL, PLL, RATE, SERIAL_PORT, SETTINGS, read_wav
from .demo_page import Feed, server
from .partners import CTRL, DATA, EVENT
from .selftest import build

SELECT, RELEASE = (EVENT, 0), (EVENT, 1)
QUIETEST, STEP, FILL = -57, 6, 800                              # dB, dB, and samples kept waiting (25 ms)


class SpiCodec(AudioCodec):
    def __init__(self, board, period=50, pll=PLL):
        self.board, self.transactions, self.pll, self.tag, self.music = board, 0, pll, DATA, None
        board.connect("audio_spi")
        board.load(build("spi_controller", PERIOD=period))
        for _ in range(3):                                      # as Linux does: three reads that go nowhere
            self._run([SELECT, (DATA, 0), RELEASE], 1)

    def start_sound(self, period=50):
        """Change to the firmware that also plays. The audio chip must already make the clocks."""
        self.board.load(build("spi_i2s", PERIOD=period))
        self.tag = CTRL
        self.board.push(1, EVENT)

    def _run(self, commands, count):
        fifo, got, deadline = self.board.fifo, [], monotonic() + 0.5
        commands = deque(commands)
        while len(got) < count or commands:
            if self.music:
                self.music.feed()
            if commands and fifo.push(commands[0][1], commands[0][0]):
                commands.popleft()
                if self.music:
                    self.music.follow()
                continue
            token = fifo.pop()
            if token:
                got.append(token)
            elif monotonic() > deadline:
                raise AssertionError(f"SPI: {len(got)} of {count} bytes came back")
        self.transactions += 1
        if any(tag != DATA for tag, _ in got):
            raise AssertionError(f"SPI: unexpected tokens {got[:8]}")
        return [value for _, value in got]

    def _message(self, data):
        return [SELECT, *((self.tag, byte) for byte in data), RELEASE]

    def write(self, register, data):
        self._run(self._message([0, register >> 8, register & 0xFF, *data]), 3 + len(data))

    def read(self, register, count=1):
        return self._run(self._message([1, register >> 8, register & 0xFF] + [0] * count), 3 + count)[3:]

    def watch_pll(self, reads, on=False):
        first = [0, PLL_CONTROL >> 8, PLL_CONTROL & 0xFF, *self.pll, PLL_ON] if on else []
        one, start = self._message([1, PLL_CONTROL >> 8, PLL_CONTROL & 0xFF] + [0] * 6), monotonic()
        got = self._run((self._message(first) if on else []) + one * reads, len(first) + 9 * reads)[len(first):]
        seconds, status = (monotonic() - start) / reads, []
        for i in range(0, len(got), 9):
            self.expect("the PLL settings", got[i + 3:i + 8], self.pll)
            status.append(got[i + 8])
        return status, seconds

    def empty_volumes(self):
        """As over I2C, but the chip may already fetch the next register at the end of a read, so that must be 0 too."""
        for register in VOLUMES:
            self.write(register, [0, 0])
        self.expect("the first volume", self.read(VOLUMES[0]), [0])
        self.write(CLOCK_CONTROL, [0x0E])

    def start(self, reads):
        """Clocks on, after an earlier test was cleaned up."""
        self.clean_start(reads)
        lock = self.lock_time(self.restart_pll(reads))
        self.write(CLOCK_CONTROL, [0x0F])
        self.expect("clock control", self.read(CLOCK_CONTROL), [0x0F])
        return lock

    def set(self, register, value):
        """Write one setting and read it back."""
        self.write(register, [value])
        self.expect(f"{register:#06x}", self.read(register), [value])


def registers(board, rounds=2500, period=50, reads=400):
    """Start values, then random bytes into the volume registers and back."""
    codec = SpiCodec(board, period)
    lock = codec.start(reads)
    for register, value in START_VALUES.items():
        codec.expect(f"start value of {register:#06x}", codec.read(register), [value])
    try:
        for _ in range(rounds):
            data = {register: list(audio_codec.os.urandom(2)) for register in VOLUMES}
            for register, pair in data.items():
                codec.write(register, pair)
            for register, pair in data.items():
                codec.expect(f"{register:#06x} and the next", codec.read(register, 2), pair)
    finally:
        codec.empty_volumes()
    if any(board.unit_flags()):
        raise AssertionError(f"SPI: pin unit flags {board.unit_flags()}")
    board.connect()
    return (f"audio chip over SPI at {50000 / period:.0f} kHz: PLL locked within {lock * 1000:.1f} ms, "
            f"{len(START_VALUES)} start values correct, {rounds * 4} random bytes written and read back, "
            f"{codec.transactions} SPI messages, 0 errors")


class Music:
    """Keeps samples waiting in the FPGA. One left and one right word leave for each sample period."""

    def __init__(self, fifo, words, fill=FILL):
        self.fifo, self.words, self.fill, self.sent, self.lowest, self.started = fifo, words, fill, 0, fill, False

    def feed(self):
        if self.done():
            return
        waiting = self.fifo.queued()
        if self.started:
            self.lowest = min(self.lowest, waiting)
        self.started = True
        block = self.words[self.sent:self.sent + max(0, self.fill - waiting) // 2 * 2]
        self.fifo.push_many(block, DATA)
        self.sent += len(block)

    def follow(self, count=4):
        """Put samples behind each SPI byte, because they share one queue. The chip holds 32 samples, about 1 ms.

        Our link needs about 87 us for one SPI byte, its answer and four samples, which last 123 us.
        """
        self.fifo.push_many(self.words[self.sent:self.sent + count], DATA)
        self.sent = min(self.sent + count, len(self.words))

    def done(self):
        return self.sent >= len(self.words)


class Player:
    """The audio chip with music, and what the buttons do. Everything runs in one thread."""

    def __init__(self, board, words, level=-30, limit=MAX_LEVEL, reads=400, fill=FILL):
        self.board, self.words, self.level, self.limit = board, words, min(level, limit), limit
        self.ears, self.feed, self.queue, self.running = "both", Feed(), deque(), True
        self.codec, self.reads, self.fill, self.error = None, reads, fill, None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def say(self, text, register=None, sent=None, answer=None, good=True):
        self.feed.add(dict(text=text, good=good, bytes=None if register is None else
                           f"write 00 {register >> 8:02X} {register & 255:02X} {sent:02X}, "
                           f"read 01 {register >> 8:02X} {register & 255:02X}: {answer:02X}"))

    def open(self):
        self.codec = codec = SpiCodec(self.board)
        codec.start(self.reads)
        settings = [*SETTINGS[1:], *((register, 0x01) for register in HEADPHONES)]          # headphones on, but muted
        for register, value in settings:
            codec.set(register, value)
        codec.set(SERIAL_PORT, 1)                               # from here on the audio chip makes the sound clocks
        sleep(0.001)
        codec.start_sound()
        self.say(f"Set up: {len(settings) + 1} settings, all read back right")

    def close(self):
        codec = self.codec
        if codec:
            codec.music = None
            for register, _ in reversed([(SERIAL_PORT, 0), *SETTINGS[1:], *((register, 0) for register in HEADPHONES)]):
                codec.write(register, [0x01 if register == 0x40EB else 0])
        self.board.connect()

    def volume(self):
        for register, ear in zip(HEADPHONES, ("left", "right")):
            on = self.ears in ("both", ear)
            value = 57 + self.level << 2 | (3 if on else 1)
            self.codec.write(register, [value])
            answer = self.codec.read(register)[0]
            self.say(f"{ear.capitalize()} ear {f'{self.level} dB' if on else 'off'}", register, value, answer,
                     answer == value)

    def press(self, name):
        if len(self.queue) < 8:
            self.queue.append(name)

    def handle(self, name):
        if name == "play":
            self.codec.music = Music(self.board.fifo, self.words, self.fill)
            self.codec.music.feed()
            self.volume()
        elif name == "stop":
            self.codec.music = None
            self.say("Stopped")
        elif name in ("left", "both", "right"):
            self.ears = name
            self.volume()
        else:
            self.level = max(QUIETEST, min(self.limit, self.level + (STEP if name == "louder" else -STEP)))
            self.volume()

    def run(self):
        try:
            self.open()
            while self.running:
                while self.queue:
                    self.handle(self.queue.popleft())
                music = self.codec.music
                if music:
                    music.feed()
                    if music.done() and not self.board.fifo.queued():
                        self.codec.music = None
                        self.say(f"The end. {music.sent} samples sent, at least {music.lowest} waiting all the time")
                sleep(0.002)
        except Exception as error:
            self.error = f"Stopped: {error}"
            self.say(self.error, good=False)
            raise
        finally:
            self.close()                                        # also after an error: headphones off

    def news(self, after):
        items = self.feed.after(after)
        return dict(items=items, next=after + len(items), playing=bool(self.codec and self.codec.music),
                    ears=self.ears, level=self.level, error=self.error)


BUTTONS = ("play", "stop", "left", "both", "right", "quieter", "louder")
PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TRIPWIRE audio over SPI</title><style>
  * { box-sizing: border-box }
  body { margin: 0; height: 100vh; display: flex; font: 2.6vh "Segoe UI", system-ui, sans-serif; color: #111; background: #fff }
  main { width: 38%; background: #f2f2f0; padding: 0 4vw; display: flex; flex-direction: column; justify-content: center; gap: 4vh }
  h1 { margin: 0; font-size: 5vh } p { margin: .5vh 0 0; color: #555 }
  .row { display: flex; gap: 1.2vw; height: 13vh }
  button { flex: 1; font: 600 3.4vh "Segoe UI", system-ui, sans-serif; border: 0; border-radius: 2.4vh; background: #fff; color: #111;
           box-shadow: 0 1px 4px #0003; cursor: pointer; transition: background .2s, color .2s }
  button:hover { background: #fafafa } button.on { background: #111; color: #fff }
  section { flex: 1; padding: 5vh 4vw; display: flex; flex-direction: column; min-width: 0 }
  #state { font-weight: 600 } #state::before { content: ""; display: inline-block; width: 1.7vh; height: 1.7vh; margin-right: 1.4vh;
           border-radius: 50%; background: #bbb } #state.ok::before { background: #1a9a3c } #state.bad::before { background: #c22 }
  #log { flex: 1; overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end; gap: 1.6vh }
  #log div { padding: 1.4vh 1.4vw; border-radius: 2.4vh; background: #ebebe8; align-self: flex-start; font-size: 3.2vh;
             animation: in .45s ease-out }
  #log small { display: block; font-size: 2.1vh; color: #666 } #log .bad { background: #fbdada }
  @keyframes in { from { opacity: 0; transform: translateY(2vh) } }
  @media (prefers-reduced-motion: reduce) { #log div { animation: none } }
</style></head><body>
<main><div><h1>TRIPWIRE</h1><p>Music over I2S and control over SPI, at once</p></div>
  <div class="row"><button data-press="play">Play</button><button data-press="stop">Stop</button></div>
  <div class="row"><button data-press="left">Left</button><button data-press="both">Both</button><button data-press="right">Right</button></div>
  <div class="row"><button data-press="quieter">Quieter</button><button data-press="louder">Louder</button></div></main>
<section><div id="state">Connecting</div><div id="log" role="log"></div></section>
<script>
const at = id => document.getElementById(id);
document.querySelectorAll("button").forEach(button => button.onclick = () =>
  fetch(button.dataset.press, { method: "POST", headers: { "X-Tripwire": "1" } }).catch(() => 0));
const mark = (name, on) => document.querySelector(`[data-press=${name}]`).classList.toggle("on", on);
async function listen() {
  let next = 0;
  for (;;) try {
    const news = await (await fetch("news?after=" + next)).json();
    next = news.next;
    at("state").textContent = news.error || "Audio chip connected over SPI";
    at("state").className = news.error ? "bad" : "ok";
    mark("play", news.playing);
    for (const ear of ["left", "both", "right"]) mark(ear, news.playing && news.ears === ear);
    for (const item of news.items) {
      const line = document.createElement("div");
      line.textContent = item.text + (item.bytes ? item.good ? " \\u2713" : ", but it read back wrong" : "");
      if (!item.good) line.className = "bad";
      if (item.bytes) line.append(Object.assign(document.createElement("small"), { textContent: item.bytes }));
      at("log").append(line);
      while (at("log").children.length > 9) at("log").firstChild.remove();
    }
  } catch { at("state").textContent = "The board does not answer"; at("state").className = "bad";
            await new Promise(done => setTimeout(done, 1000)); next = 0; at("log").textContent = "" }
}
listen();
</script></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bitfile")
    parser.add_argument("wav", nargs="?")
    parser.add_argument("--test", action="store_true", help="check the registers, without sound")
    parser.add_argument("--start", type=float, default=0, help="where in the WAV file to start, in seconds")
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--level", type=int, default=-30, help="dB")
    parser.add_argument("--off-ears", action="store_true", help="allow up to 0 dB: only for headphones on a table")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    from .pynq_z2 import open_board
    board = open_board(args.bitfile)
    if args.test or not args.wav:
        for period in (50, 10):
            print(registers(board, period=period), flush=True)
        return
    words = read_wav(args.wav, args.start, args.seconds, FULL_LOUD) if args.off_ears else \
        read_wav(args.wav, args.start, args.seconds)
    player = Player(board, words, args.level, 0 if args.off_ears else MAX_LEVEL)
    player.thread.start()
    web = server(PAGE, ("", args.port), player.news,
                 {name: lambda _, name=name: player.press(name) for name in BUTTONS})
    print(f"READY: open http://192.168.2.99:{args.port} (or the board's other address)", flush=True)
    try:
        web.serve_forever()
    finally:
        player.running = False
        player.thread.join(3)


if __name__ == "__main__":
    main()
