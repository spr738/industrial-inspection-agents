"""Local HTTP dashboard and JSON API. Intended for local demonstration only."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .agents import inspect
from .images import decode_png, encode_gray, fixture
from .store import Store

STATIC = Path(__file__).parent / "static"
MAX_BODY = 8 * 1024 * 1024


def handler_for(store):
    class Handler(BaseHTTPRequestHandler):
        def send(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def json(self, status, obj):
            self.send(status, json.dumps(obj).encode(), "application/json")

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                self.send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/api/health":
                self.json(200, {"status": "ok"})
            elif path == "/api/inspections":
                self.json(200, store.list())
            elif path.startswith("/api/inspections/"):
                parts = path.split("/")
                if len(parts) == 5 and parts[4] == "image":
                    data = store.image(parts[3])
                    if data is not None:
                        self.send(200, data, "image/png")
                        return
                elif len(parts) == 4:
                    item = store.get(parts[3])
                    if item:
                        self.json(200, item)
                        return
                self.json(404, {"error": "Not found"})
            else:
                self.json(404, {"error": "Not found"})

        def do_POST(self):
            path = urlsplit(self.path).path
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size < 0 or size > MAX_BODY:
                    self.json(413, {"error": "Request too large"})
                    return
                body = self.rfile.read(size)
                if path == "/api/demo":
                    image = encode_gray(fixture())
                    self.json(201, store.save(inspect(decode_png(image)), image))
                elif path == "/api/inspections":
                    rows = decode_png(body)
                    self.json(201, store.save(inspect(rows), body))
                elif path.startswith("/api/inspections/") and path.endswith("/review"):
                    parts = path.split("/")
                    if len(parts) != 5:
                        raise ValueError("Invalid review path")
                    data = json.loads(body)
                    if not isinstance(data, dict):
                        raise ValueError("Expected JSON object")
                    self.json(200, store.review(parts[3], data.get("decision"), data.get("note", "")))
                else:
                    self.json(404, {"error": "Not found"})
            except (ValueError, UnicodeError) as exc:
                self.json(400, {"error": str(exc)})
    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="data/inspections.sqlite3")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(Store(args.db)))
    print(f"Inspection dashboard: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
