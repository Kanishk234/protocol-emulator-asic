"""Serve the local editor or replay one saved experiment from the CLI."""

import argparse
import json
import os
import subprocess
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from tripide.experiments import EXAMPLES, preset

ASSETS = Path(__file__).with_name("web")
TOOLS = Path(__file__).resolve().parents[1]
WORKER_TIMEOUT = 40


def run_request(session, *, simulate=True):
    payload = json.dumps({"session": session, "simulate": simulate})
    python_path = os.pathsep.join(filter(None, (str(TOOLS), os.environ.get("PYTHONPATH"))))
    try:
        worker = subprocess.run(
            [sys.executable, "-m", "tripide.worker"], input=payload, text=True,
            stdout=subprocess.PIPE, timeout=WORKER_TIMEOUT, check=True,
            env=os.environ | {"PYTHONPATH": python_path},
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"This run exceeded the {WORKER_TIMEOUT}-second time limit.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("The IDE worker stopped unexpectedly. Check the server terminal.") from exc
    return json.loads(worker.stdout)


class Handler(BaseHTTPRequestHandler):
    def send(self, data, kind, status=HTTPStatus.OK):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def json(self, value, status=HTTPStatus.OK):
        self.send(json.dumps(value).encode(), "application/json", status)

    def local(self):
        origin = f"127.0.0.1:{self.server.server_port}"
        return (self.headers.get("Host") == origin
                and self.headers.get("Origin", f"http://{origin}") == f"http://{origin}")

    def do_GET(self):
        if not self.local():
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        path = urlsplit(self.path).path
        assets = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript"),
                  "/style.css": ("style.css", "text/css")}
        if path in assets:
            file, kind = assets[path]
            self.send((ASSETS / file).read_bytes(), kind)
        elif path == "/api/examples":
            self.json({key: label for key, (label, *_) in EXAMPLES.items()})
        elif path.startswith("/api/example/") and path.rsplit("/", 1)[-1] in (*EXAMPLES, "sandbox"):
            self.json(preset(path.rsplit("/", 1)[-1]))
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        if not self.local():
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.path not in {"/api/compile", "/api/run"}:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 300_000:
                raise ValueError("Expected a JSON session of at most 300 KB.")
            session = json.loads(self.rfile.read(size))
            if not isinstance(session, dict):
                raise ValueError("Expected a JSON session object.")
            result = run_request(session, simulate=self.path.endswith("/run"))
            self.json(result, HTTPStatus.BAD_REQUEST if "error" in result else HTTPStatus.OK)
        except ValueError as exc:
            self.json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except RuntimeError as exc:
            self.json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--replay", type=Path, help="rerun a saved session and print check results")
    args = parser.parse_args()
    if args.replay:
        try:
            session = json.loads(args.replay.read_text(encoding="utf-8"))
            result = run_request(session)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
        if "error" in result:
            parser.error(result["error"])
        print(json.dumps({key: result[key] for key in ("passed", "checks", "warnings")}, indent=2))
        return int(not result["passed"])
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"TRIPWIRE IDE · http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
