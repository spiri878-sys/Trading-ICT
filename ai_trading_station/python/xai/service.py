"""Local service: Brain loop + Control Room server on 127.0.0.1 only.

- GET  /api/state   -> {brain, executor, audit_tail, files_age}         (header X-XAI-Token required)
- GET  /api/stream  -> Server-Sent Events, one state per second         (?token=... because EventSource has no headers)
- POST /api/command -> body = command ALREADY SIGNED in the browser with the user's secret (HMAC-SHA256, WebCrypto).
                       The service never knows the secret: it only checks the shape, then writes cmd_<id>.json
                       atomically for the Executor, which verifies the signature and every rule (commands.py).
- GET  /            -> static dashboard (dashboard/dist)
Push uses SSE instead of WebSocket: one-way updates + POST for commands, no extra dependency; the token and the
localhost-only binding are the same protection. Never binds to 0.0.0.0: remote access only through an SSH/RDP tunnel.
"""
from __future__ import annotations

import hmac
import json
import mimetypes
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import protocol

MAX_BODY = 4096
ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,40}$")


def snapshot(files: Path) -> dict:
    out = {"utc": int(time.time())}
    for name, key in (("brain_state.json", "brain"), ("exec_state.json", "executor"), ("result.json", "last_result")):
        p = files / name
        try:
            out[key] = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            out[key] = None
    ex = out.get("executor") or {}
    for k in ("executed", "cmd_seen"):                     # internal lists: not needed by the dashboard
        ex.pop(k, None)
    try:
        lines = (files / "decisions.jsonl").read_text().splitlines()[-20:]
        out["audit_tail"] = [json.loads(x) for x in lines]
    except (OSError, json.JSONDecodeError):
        out["audit_tail"] = []
    return out


def check_command_shape(body: bytes) -> tuple[bool, str, str]:
    """Shape only (the Executor verifies the signature). Returns (ok, reason, command_id)."""
    if len(body) > MAX_BODY:
        return False, "TOO_LARGE", ""
    if not body.isascii():
        return False, "SCHEMA_INVALID", ""
    try:
        w = json.loads(body)
        payload, sig = w["payload"], w["hmac"]
        if not isinstance(payload, str) or not re.fullmatch(r"[0-9a-f]{64}", sig or ""):
            return False, "SCHEMA_INVALID", ""
        p = json.loads(payload)
        cid = p.get("command_id", "")
    except (ValueError, KeyError, TypeError, AttributeError):
        return False, "SCHEMA_INVALID", ""
    if not isinstance(cid, str) or not ID_RE.match(cid):
        return False, "BAD_COMMAND_ID", ""
    if p.get("schema") != "xai.command" or p.get("source") != "dashboard_user":
        return False, "SCHEMA_INVALID", ""
    return True, "QUEUED", cid


def make_handler(files: Path, token: str, static: Path | None):
    class H(BaseHTTPRequestHandler):
        server_version = "XAI"

        def log_message(self, *a):          # quiet
            pass

        def _auth(self, q=None) -> bool:
            t = self.headers.get("X-XAI-Token") or (q or {}).get("token", [""])[0]
            return bool(token) and hmac.compare_digest(t, token)

        def _send(self, code, obj, ctype="application/json"):
            b = obj if isinstance(obj, bytes) else json.dumps(obj, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self' data:")
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/api/state":
                return self._send(200, snapshot(files)) if self._auth(q) else self._send(401, {"error": "token"})
            if u.path == "/api/stream":
                if not self._auth(q):
                    return self._send(401, {"error": "token"})
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    while True:
                        self.wfile.write(b"data: " + json.dumps(snapshot(files), default=str).encode() + b"\n\n")
                        self.wfile.flush()
                        time.sleep(1)
                except (BrokenPipeError, ConnectionResetError):
                    return
            if static is None:
                return self._send(404, {"error": "no dashboard build"})
            rel = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
            root = static.resolve()
            p = (root / rel).resolve()
            if root not in p.parents or not p.is_file():
                return self._send(404, {"error": "not found"})
            return self._send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "application/octet-stream")

        def do_POST(self):
            u = urlparse(self.path)
            if u.path != "/api/command":
                return self._send(404, {"error": "not found"})
            if not self._auth():
                return self._send(401, {"error": "token"})
            n = int(self.headers.get("Content-Length", "0") or 0)
            body = self.rfile.read(min(n, MAX_BODY + 1))
            ok, why, cid = check_command_shape(body)
            if not ok:
                return self._send(400, {"status": why})
            target = files / f"cmd_{cid}.json"
            if target.exists():
                return self._send(409, {"status": "DUPLICATE_ID"})
            protocol.write_atomic(target, body.decode("ascii", errors="strict"))
            return self._send(202, {"status": why, "command_id": cid,
                                    "note": "l'Executor verifica firma e regole; esito in exec_state / XAI_events.csv"})
    return H


def serve(files: Path, token: str, port: int = 8765, static: Path | None = None) -> ThreadingHTTPServer:
    if len(token) < 24:
        raise ValueError("token too short (>= 24 random characters)")
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(files, token, static))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
