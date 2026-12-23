"""Vercel preview-only deterministic Baník endpoint. No paid model or private eGov."""
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from banik_runtime.tools.banik_chat import MAX_BODY, chat  # noqa: E402


def preview_enabled():
    # Missing system environment variables fail closed, including production.
    return os.environ.get("VERCEL_ENV") == "preview"


def dispatch(method, headers, body=b""):
    """Testable HTTP adapter; no environment-controlled credentials or private path."""
    if not preview_enabled():
        return 503, {"error": "Baník je povolený iba v testovacom prostredí."}
    if method == "GET":
        return 200, {"available": True, "model_available": False, "mode": "preview"}
    if method != "POST":
        return 405, {"error": "Nepovolená metóda."}
    host = headers.get("Host", "")
    origin = headers.get("Origin", "")
    # Preview requests come from the same HTTPS Vercel hostname. No CORS.
    if not re.fullmatch(r"[a-z0-9.-]+\.vercel\.app", host) or origin != "https://" + host:
        return 403, {"error": "Nepovolený pôvod požiadavky."}
    if headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
        return 415, {"error": "Vyžaduje sa JSON."}
    if not 0 < len(body) <= MAX_BODY:
        return 413, {"error": "Príliš veľká požiadavka."}
    try:
        # Even if the caller opts in, no model/RSS network calls are enabled.
        data = chat(json.loads(body), planner=None, allow_live_notices=False)
    except (ValueError, TypeError, KeyError, OSError):
        return 400, {"error": "Otázku alebo filtre sa nepodarilo spracovať. Skontroluj dátum a čas."}
    return 200, data


class handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send_json(*dispatch("GET", self.headers))

    def do_POST(self):
        if not preview_enabled():
            return self.send_json(503, {"error": "Baník je povolený iba v testovacom prostredí."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= MAX_BODY:
            return self.send_json(413, {"error": "Príliš veľká požiadavka."})
        self.send_json(*dispatch("POST", self.headers, self.rfile.read(size)))
