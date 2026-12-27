"""A remote control for a TV, as a web page. The board serves it, TRIPWIRE does the talking (programs/hdmi_cec.trw).

It also shows a text on the TV. TRIPWIRE sends the letters with programs/uart.trw, and text_screen.v in the FPGA draws them.

On the board, in the folder tools, with an HDMI cable from the HDMI OUT port to input 1 of the TV:

    sudo -E python3 -m host.tv_remote ../tripwire_pynq_z2.bit --input 1

Then open http://BOARD:8000 on a computer. Everybody who can reach the board can press the buttons.
"""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import sleep

from .cec import Remote
from .screen import layout

# No volume: the LG TV that we tried confirms those keys and ignores them (fpga/pynq-z2/RESULTS.md).
BUTTONS = {"on": Remote.turn_on, "off": Remote.turn_off, "ask": Remote.ask}

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TRIPWIRE TV remote</title>
<style>
  * { box-sizing: border-box; margin: 0 }
  body { height: 100vh; display: grid; grid-template-columns: 38vw 1fr; color: #111; background: #fff; overflow: hidden;
         font: 2.8vh "Segoe UI", system-ui, sans-serif }
  aside { background: #f3f3f1; padding: 6vh 4vw; display: flex; flex-direction: column; justify-content: center; gap: 5vh }
  h1 { font-size: 5vh; line-height: 1.1 }
  aside p { color: #555; margin-top: 1vh }
  .row { display: flex; gap: 1.2vw }
  button { flex: 1; height: 16vh; font: 600 4vh "Segoe UI", system-ui, sans-serif; color: #111; background: #fff;
           border: 0; border-radius: 2.4vh; box-shadow: 0 1px 4px #0003; cursor: pointer }
  form button { flex: none; width: 9vw }
  input[id=text] { flex: 1; min-width: 0; font: 600 3.2vh "Segoe UI", system-ui, sans-serif; padding: 0 1.4vw; border: 0;
                   border-radius: 2.4vh; box-shadow: 0 1px 4px #0003; text-transform: uppercase }
  button:hover { background: #fafafa; box-shadow: 0 2px 8px #0004 }
  button:active, button.sent { background: #111; color: #fff }
  main { padding: 5vh 4vw 3vh; display: flex; flex-direction: column; min-height: 0 }
  #state { font-weight: 600; display: flex; align-items: center; gap: .8vw }
  #state::before { content: ""; width: 1.8vh; height: 1.8vh; border-radius: 50%; background: #bbb }
  #state.on::before { background: #1a8f3c }
  #chat { flex: 1; min-height: 0; overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end;
          gap: 2vh; padding: 3vh 0; mask-image: linear-gradient(transparent, #000 9vh) }
  .says { max-width: 85%; align-self: flex-end; text-align: right }
  .tv { align-self: flex-start; text-align: left }
  .bubble { display: inline-block; padding: 1.5vh 1.5vw; border-radius: 2.6vh; font-size: 3.8vh; color: #fff; background: #111 }
  .tv .bubble { color: #111; background: #e9e9e6 }
  .says small { display: block; margin-top: .6vh; font-size: 2.2vh; color: #666 }
  .says small.bad { color: #b00020 }
  code { display: none; font: 2.2vh Consolas, monospace; color: #666; margin-top: .6vh }
  .extra { display: none }
  .bytes code { display: block }
  .bytes .extra { display: block }
  .bytes .extra .bubble { font-size: 2.6vh; opacity: .6 }
  label { align-self: flex-end; font-size: 2vh; color: #777; cursor: pointer }
</style></head><body>
<aside>
  <div><h1>TRIPWIRE</h1><p>TV remote over an HDMI cable</p></div>
  <div class="row"><button data-press="on">On</button><button data-press="off">Off</button></div>
  <div class="row"><button data-press="ask">Who are you?</button></div>
  <form class="row"><input id="text" maxlength="60" value="TRIPWIRE" aria-label="Text for the TV"
    autocomplete="off" spellcheck="false"><button>Show</button></form>
</aside>
<main><div id="state">Looking for a TV</div><div id="chat"></div>
<label><input type="checkbox" id="bytes"> Show the bytes</label></main>
<script>
const at = id => document.getElementById(id), OK = " \u2713";
const OURS = { "04": "Turn on", "36": "Turn off", "8C": "Who made you?", "8F": "Are you on?", "47": "My name is TRIPWIRE" };
const ASKED = { "8C": "87", "8F": "90", "04": "90", "36": "90" }, expect = new Set();   // message: answer
let after = 0, first = true, last = null, maker = "";
const waiting = [], CALM = matchMedia("(prefers-reduced-motion: reduce)").matches;
// What a person should read, or null for the housekeeping between the two devices.
function plain(e) {
  const [, code] = e.hex.split(" ");
  if (e.ours && ASKED[code] && e.confirmed) expect.add(ASKED[code]);
  if (e.screen) return "Show \\u201c" + e.text + "\\u201d";
  if (e.ours) return OURS[code] || null;
  if (e.sender !== 0) return null;
  // A TV also repeats its maker every few seconds, unasked: show only answers.
  if (code === "87" || code === "90") return expect.delete(code) ? e.text.replace("I am", "I'm") : null;
  if (code === "46") return "What is your name?";
  if (code === "44") return "Someone pressed \u201c" + e.text.replace("button: ", "") + "\u201d on my remote";
  return null;
}
function state(text, on) { at("state").textContent = text; at("state").className = on ? "on" : ""; }
// Older messages glide up to make room, and the new one fades in.
function glide(box) {
  const room = box.offsetHeight && box.offsetHeight + parseFloat(getComputedStyle(at("chat")).rowGap);
  if (CALM || !room) return;
  const how = { duration: 600, easing: "cubic-bezier(.22, .8, .3, 1)" };
  for (const child of at("chat").children)
    child.animate([{ transform: `translateY(${room}px)` }, { transform: "none" }], how);
  box.animate([{ opacity: 0 }, { opacity: 1 }], how);
}
// One message at a time, faster if many are waiting.
function next() {
  const e = waiting.shift();
  const seen = e && show(e, true);
  setTimeout(next, !e ? 60 : seen ? Math.max(120, 550 - 60 * waiting.length) : 0);
}
// Returns whether there is something new to read.
function show(e, gently) {
  const toTv = e.ours && e.receiver === 0 && !e.screen, text = plain(e);
  if (!e.ours && e.sender === 0 && e.text.startsWith("I am made by ")) maker = e.text.slice(13) + " ";
  if (toTv || (!e.ours && e.sender === 0))
    e.confirmed || !e.ours ? state(maker + "TV connected", true) : state("No TV is answering", false);
  if (first && toTv && !e.confirmed) return false;          // from before the TV was plugged in
  if (last && text && last.hex === e.hex && last.confirmed === e.confirmed) {
    last.bubble.textContent = text + " \u00d7" + ++last.count;
    return true;
  }
  const box = document.createElement("div"), bubble = document.createElement("span"), hex = document.createElement("code");
  box.className = "says" + (e.ours ? "" : " tv") + (text ? "" : " extra");
  bubble.className = "bubble";
  bubble.textContent = text || e.text;
  hex.textContent = e.hex;
  box.append(bubble);
  if (toTv || e.screen) {
    const note = document.createElement("small");
    note.textContent = !e.confirmed ? "No answer" : (e.screen ? "The screen got it" : "The TV got it") + OK;
    note.className = e.confirmed ? "" : "bad";
    box.append(note);
  }
  box.append(hex);
  at("chat").append(box);
  while (at("chat").children.length > 40) at("chat").firstChild.remove();
  if (text) last = { hex: e.hex, confirmed: e.confirmed, count: 1, bubble };
  if (gently) glide(box);
  return box.offsetHeight > 0;
}
async function poll() {
  try {
    const news = await (await fetch("log?after=" + after)).json();
    if (news.next < after) location.reload();               // the board has started again
    if (first) news.log.forEach(e => show(e, false));
    else waiting.push(...news.log);
    after = news.next;
    if (after) first = false;
    if (news.error) state(news.error, false);
  } catch { state("No connection to the board", false); }
  setTimeout(poll, 150);
}
function send(button, path, body) {
  button.classList.add("sent");
  setTimeout(() => button.classList.remove("sent"), 200);
  fetch(path, { method: "POST", body }).catch(() => 0);
}
document.querySelectorAll("[data-press]").forEach(button =>
  button.onclick = () => send(button, "press/" + button.dataset.press));
document.querySelector("form").onsubmit = event => {
  event.preventDefault();
  if (at("text").value.trim()) send(event.submitter, "show", at("text").value);
};
at("bytes").onchange = () => at("chat").classList.toggle("bytes", at("bytes").checked);
poll();
next();
</script></body></html>
"""


class Session:
    """Runs the remote in a thread of its own. The web server only leaves button names and reads the log."""

    def __init__(self, make_remote, write_screen=None):
        """`write_screen(text)` shows a text and returns whether the screen got it."""
        self.entries, self.presses, self.lock, self.error = [], [], threading.Lock(), None
        self.write_screen = write_screen
        self.remote = make_remote(self.record)
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)

    def record(self, entry):
        with self.lock:
            self.entries.append(entry)
        print("->" if entry["ours"] else "<-", entry["hex"], "|", entry["text"], "|",
              "confirmed" if entry["confirmed"] else "NOT confirmed", f"| tries {entry['tries']}", flush=True)

    def _run(self):
        try:
            self.remote.introduce()
            while self.running:
                with self.lock:
                    presses, self.presses = self.presses, []
                for name, text in presses:
                    if name == "show":
                        self._show(text)
                    else:
                        BUTTONS[name](self.remote)
                if not self.remote.work():
                    sleep(0.002)
        except Exception as error:
            self.error = f"Stopped: {error}"
            raise

    def _show(self, text):
        while self.remote.outbox:                           # first say everything that is waiting
            self.remote.work()
        good = self.write_screen(text)
        self.remote.start_over()
        self.record(dict(screen=True, ours=True, hex=layout(text).hex(" ").upper(), text=" ".join(text.upper().split()),
                         tries=1, confirmed=good, sender=None, receiver=None))

    def press(self, name, text=None):
        with self.lock:
            if len(self.presses) + len(self.remote.outbox) < 12:            # no long queue behind a fast finger
                self.presses.append((name, text))

    def news(self, after):
        with self.lock:
            return dict(log=self.entries[after:][-14:], next=len(self.entries), error=self.error)


def server(session, address):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, kind="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path == "/":
                self.reply(PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/log" and query.startswith("after=") and query[6:].isdigit():
                self.reply(json.dumps(session.news(int(query[6:]))).encode())
            else:
                self.reply(b"{}", status=404)

        def do_POST(self):
            if self.path == "/show" and session.write_screen:
                text = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 400)).decode("utf-8", "replace")
                try:
                    layout(text)
                except ValueError as error:
                    return self.reply(json.dumps(dict(error=str(error))).encode(), status=400)
                session.press("show", text)
                return self.reply(b"{}")
            name = self.path.removeprefix("/press/")
            if name not in BUTTONS:
                return self.reply(b"{}", status=404)
            session.press(name)
            self.reply(b"{}")

        def log_message(self, *_):
            pass

    return ThreadingHTTPServer(address, Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bitfile", type=Path)
    parser.add_argument("--input", type=int, default=1, choices=range(1, 5), help="the HDMI input of the TV")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    import tripc

    from .pynq_z2 import open_board
    board = open_board(args.bitfile)
    programs = Path(__file__).resolve().parents[2] / "programs"
    image, uart = (tripc.compile_file(programs / f"{name}.trw")[0] for name in ("hdmi_cec", "uart"))

    def write_screen(text):
        try:
            return board.write_screen(text, uart)
        finally:
            board.load(image)                               # back to the TV's control wire

    board.connect("tv")                                     # no picture before the first text
    board.load(image)
    session = Session(lambda log: Remote(board, args.input, log=log, restart=lambda: board.load(image)), write_screen)
    session.thread.start()
    web = server(session, ("", args.port))
    print(f"READY: open http://192.168.2.99:{args.port} (or the board's other address)", flush=True)
    try:
        web.serve_forever()
    finally:
        session.running = False
        session.thread.join(2)
        board.connect(None)                                 # let go of the wire


if __name__ == "__main__":
    main()
