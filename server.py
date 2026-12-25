import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from cluster import Cluster

ADDRESS = ("127.0.0.1", 3043)
HOST = f"{ADDRESS[0]}:{ADDRESS[1]}"
WEB = Path(__file__).with_name("web")
FILES = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css",
         "/network.js": "network.js", "/geist.woff2": "geist.woff2"}
TYPES = {".html": "text/html", ".js": "text/javascript", ".woff2": "font/woff2", ".css": "text/css"}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def local(self):
        return self.headers.get("Host") == HOST and self.headers.get("Origin", "http://" + HOST) == "http://" + HOST

    def send(self, status, content, mime="application/json"):
        if mime == "application/json":
            content = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        if status != 204:
            self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if not self.local():
            return self.send(403, {"error": "Local requests only."})
        if self.path == "/api/state":
            with self.server.lock:
                cluster = self.server.cluster
                snapshot = None if self.headers.get("X-Quorum-Version") == cluster.version else cluster.snapshot()
            return self.send(200, snapshot) if snapshot else self.send(204, b"", "text/plain")
        if self.path not in FILES:
            return self.send(404, {"error": "Unknown resource."})
        path = WEB / FILES[self.path]
        return self.send(200, path.read_bytes(), TYPES[path.suffix])

    def do_POST(self):
        if not self.local():
            return self.send(403, {"error": "Local requests only."})
        if self.path != "/api/command":
            return self.send(404, {"error": "Unknown operation."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 2048 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a JSON request under 2 KiB.")
            payload = json.loads(self.rfile.read(length))
            with self.server.lock:
                cluster = self.server.cluster
                result = cluster.command(payload)
                snapshot = cluster.snapshot()
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            return self.send(400, {"error": "Invalid JSON."})
        except ValueError as error:
            return self.send(400, {"error": str(error)})
        self.send(result["status"], {"result": result, "state": snapshot})


if __name__ == "__main__":
    with ThreadingHTTPServer(ADDRESS, Handler) as server:
        server.cluster = Cluster()
        server.lock = Lock()
        print(f"Quorum at http://{HOST}/", flush=True)
        server.serve_forever()
