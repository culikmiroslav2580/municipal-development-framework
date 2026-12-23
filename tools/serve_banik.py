"""Local pilot only: serve Handlová portal and its same-origin Baník API."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .banik_chat import MAX_BODY, ModelPlanner, chat
else:
    from banik_chat import MAX_BODY, ModelPlanner, chat

ROOT = Path(__file__).resolve().parents[1] / "portal" / "public"
# Do not serve arbitrary workspace paths, raw eGov or source snapshots.
STATIC = {".html", ".js", ".css", ".json", ".ics", ".xml", ".txt", ".png", ".jpg", ".webp", ".svg", ".pdf", ".py", ".md"}
MIME = {".html":"text/html; charset=utf-8", ".js":"text/javascript; charset=utf-8",
        ".css":"text/css; charset=utf-8", ".json":"application/json", ".svg":"image/svg+xml",
        ".png":"image/png", ".jpg":"image/jpeg", ".webp":"image/webp", ".pdf":"application/pdf",
        ".xml":"application/xml", ".ics":"text/calendar", ".py":"text/plain; charset=utf-8",
        ".md":"text/plain; charset=utf-8", ".txt":"text/plain; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        # No questions, query strings, raw request bodies or IP telemetry in pilot logs.
        pass

    def respond(self, status, content, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def json(self, status, payload):
        self.respond(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def valid_host(self):
        return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}",
                                            f"localhost:{self.server.server_port}"}

    def do_GET(self):
        if not self.valid_host():
            return self.json(403, {"error":"Lokálny pilot."})
        path = urlsplit(self.path).path
        if path == "/api/banik":
            return self.json(200, {"available":True,"model_available":self.server.planner is not None})
        relative = path.lstrip("/") or "index.html"
        target = (ROOT / relative).resolve()
        if not target.is_relative_to(ROOT.resolve()) or target.suffix not in STATIC or not target.is_file():
            return self.json(404, {"error":"Stránka sa nenašla."})
        # The repository's versioned public directory contains reviewed portal assets only.
        self.respond(200, target.read_bytes(), MIME[target.suffix])

    def do_POST(self):
        if not self.valid_host() or self.path != "/api/banik":
            return self.json(403, {"error":"Nedovolený prístup."})
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.headers["Host"]:
            return self.json(403, {"error":"Cudzí pôvod požiadavky."})
        if self.headers.get_content_type() != "application/json":
            return self.json(415, {"error":"Vyžaduje sa JSON."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BODY:
                return self.json(413, {"error":"Príliš veľká požiadavka."})
            self.connection.settimeout(5)
            data = json.loads(self.rfile.read(size))
            result = chat(data, planner=self.server.planner, allow_live_notices=self.server.live_notices)
        except (OSError, ValueError, TypeError, KeyError):
            return self.json(400, {"error":"Otázku alebo filtre sa nepodarilo spracovať. Skontroluj dátum a čas."})
        self.json(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--live-notices", action="store_true", help="Allow fixed official RSS fetch")
    args = parser.parse_args()
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.planner = ModelPlanner.from_env()
        server.live_notices = args.live_notices
        print(f"Baník: http://127.0.0.1:{server.server_port}/banik.html", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
