"""A small web server for the demo pages on the board: one page, a feed of news, and buttons."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Condition


class Feed:
    """A growing list. A page asks for everything after number n, and the answer waits until there is something."""

    def __init__(self):
        self.items, self.changed = [], Condition()

    def add(self, *items):
        with self.changed:
            self.items.extend(items)
            self.changed.notify_all()

    def after(self, number, wait=10):
        with self.changed:
            self.changed.wait_for(lambda: len(self.items) > number, wait)
            return self.items[number:number + 20000]


def server(page, address, news, actions):
    """`news(n)` gives an object for the page. `actions` maps names to functions that get the text that was sent."""
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, kind="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path, _, number = self.path.partition("?after=")
            if self.path == "/":
                self.reply(page.encode(), "text/html; charset=utf-8")
            elif path == "/news" and number.isdigit():
                self.reply(json.dumps(news(int(number))).encode())
            else:
                self.reply(b"{}", status=404)

        def do_POST(self):
            text = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 4000)).decode("utf-8", "replace")
            action = actions.get(self.path[1:])
            # Another web site in the same browser cannot send this header, so it cannot press our buttons.
            if action is None or self.headers.get("X-Tripwire") != "1":
                return self.reply(b"{}", status=404)
            action(text)
            self.reply(b"{}")

        def log_message(self, *_):
            pass

    web = ThreadingHTTPServer(address, Handler)
    web.daemon_threads = True
    return web
