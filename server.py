import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from cluster import prepare, run

ADDRESS = "127.0.0.1:3025"
WEB = Path(__file__).with_name("web")
FILES = {"index.html":"text/html", "app.js":"text/javascript", "style.css":"text/css",
         "geist.woff2":"font/woff2", "runs.json":"application/json"}
busy = Lock()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def local(self):
        return (self.headers.get("Host") == ADDRESS and
                self.headers.get("Origin", "http://"+ADDRESS) == "http://"+ADDRESS)

    def headers_for(self, status, mime):
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()

    def emit(self, record):
        self.wfile.write((json.dumps(record, separators=(",", ":"))+"\n").encode())

    def error(self, status, message):
        self.headers_for(status, "application/json")
        self.emit(dict(type="error", error=message))

    def do_GET(self):
        if not self.local():
            return self.error(403, "Open the local address.")
        name = self.path.removeprefix("/") or "index.html"
        if name not in FILES:
            return self.error(404, "Unknown page.")
        try:
            content = (WEB / name).read_bytes()
        except OSError:
            return self.error(503, "Trace unavailable. Check the local files.")
        self.headers_for(200, FILES[name])
        self.wfile.write(content)

    def do_POST(self):
        if not self.local():
            return self.error(403, "Open the local address.")
        if self.path != "/api/run":
            return self.error(404, "Unknown operation.")
        size = self.headers.get("Content-Length", "")
        if (self.headers.get_content_type() != "application/json" or self.headers.get("Transfer-Encoding")
                or not size.isascii() or not size.isdigit() or len(size)>4 or int(size)>4096):
            return self.error(400, "Use a short JSON request.")
        try:
            body = json.loads(self.rfile.read(int(size)))
            if type(body) is not dict or set(body) != {"policy","fail","prompt"}:
                return self.error(400, "Expected policy, fail and prompt.")
            jobs = prepare(**body)
        except (ValueError, RecursionError, TypeError):
            return self.error(400, "Check the policy and use a prompt up to 128 GPT-2 tokens.")
        if not busy.acquire(blocking=False):
            return self.error(429, "A workload is running. Retry when it finishes.")
        try:
            self.headers_for(200, "application/x-ndjson")
            result = run(body["policy"], body["fail"], jobs, self.emit)
            self.emit(dict(type="result", run=result))
        except (BrokenPipeError, ConnectionResetError):
            return
        except (RuntimeError, OSError, EOFError):
            self.emit(dict(type="error", error="Pipeline unavailable. Check the weights and retry."))
        finally:
            busy.release()


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 3025), Handler) as httpd:
        print("Mesh at http://"+ADDRESS, flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
