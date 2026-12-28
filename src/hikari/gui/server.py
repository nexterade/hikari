"""Loopback-only HTTP server for the GUI. Every request needs the per-run token."""
from __future__ import annotations

import json
import pkgutil
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from ..core.errors import GitError
from . import api, files

ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}
CSP = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
MAX_BODY = 4_000_000


def _flag(value) -> bool:
    return value in (True, "1", "true")


GET = {
    "/api/state": lambda q: api.state(q.get("path", "")),
    "/api/list": lambda q: files.list_dir(q.get("path", ""), _flag(q.get("root"))),
    "/api/file": lambda q: files.read_text(q.get("path", ""), _flag(q.get("root"))),
    "/api/actions": lambda q: api.actions(q.get("path", "")),
    "/api/buttons": lambda q: {"buttons": api.buttons()},
}
POST = {
    "/api/save": lambda b: files.save_text(b["path"], b["content"], str(b.get("mtime", "0")), _flag(b.get("root"))),
    "/api/fs": lambda b: {"path": files.operate(b["op"], b["path"], b.get("name", ""))},
    "/api/command": lambda b: api.command(b["path"], b["name"], str(b.get("value", ""))),
    "/api/button": lambda b: {"buttons": api.save_button(b["label"], b.get("cmd", ""))},
    "/api/run-button": lambda b: api.run_button(b["path"], b["label"]),
    "/api/project": lambda b: {"projects": (api.remove_project if b.get("remove") else api.add_project)(b["path"])},
}


class Handler(BaseHTTPRequestHandler):
    server_version = "HIKARI"

    def log_message(self, *args):
        pass  # URLs can carry the token

    def _send(self, status: int, body: bytes, kind: str, cookie: str | None = None):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: dict):
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def _allowed(self, query: dict) -> bool:
        port = self.server.server_address[1]
        if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            return False  # DNS rebinding
        cookies = dict(c.strip().split("=", 1) for c in self.headers.get("Cookie", "").split(";") if "=" in c)
        given = cookies.get(f"hk{port}") or query.get("t", "")
        return secrets.compare_digest(given.encode(), self.server.token.encode())

    def _handle(self, method: str):
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not self._allowed(query):
            return self._json(403, {"error": "Forbidden: open the address printed by 'hikari gui'."})
        try:
            if method == "GET" and url.path in ASSETS:
                name, kind = ASSETS[url.path]
                cookie = f"hk{self.server.server_address[1]}={self.server.token}; HttpOnly; SameSite=Strict; Path=/"
                return self._send(200, pkgutil.get_data(__package__, f"web/{name}"), kind, cookie)
            if method == "GET" and url.path in GET:
                return self._json(200, GET[url.path](query))
            if method == "POST" and url.path in POST:
                # A cross-site form cannot send this header without a preflight, which we never answer.
                if self.headers.get("X-Hikari") != "1":
                    return self._json(403, {"error": "Missing request header."})
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    return self._json(413, {"error": "Request too large or empty."})
                return self._json(200, POST[url.path](json.loads(self.rfile.read(length))))
            return self._json(404, {"error": "Not found."})
        except (GitError, ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
            return self._json(400, {"error": str(exc) or type(exc).__name__})

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


def create_server(port: int = 8737, token: str | None = None) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.token = token or secrets.token_urlsafe(24)
    return server


def serve(path, port: int = 8737, stop_on_stdin_close: bool = False) -> None:
    try:
        server = create_server(port)
    except OSError:
        server = create_server(0)  # preferred port is busy
    address = f"http://127.0.0.1:{server.server_address[1]}/?t={server.token}&path="
    from urllib.parse import quote
    print(f"HIKARI_GUI {address}{quote(str(path))}", flush=True)
    print("Open that address in a browser on this device. Ctrl+C stops the server.", flush=True)
    if stop_on_stdin_close:  # the APK holds our stdin; when the app dies, so do we
        def watch():
            sys.stdin.buffer.read()
            server.shutdown()
        threading.Thread(target=watch, daemon=True).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()
