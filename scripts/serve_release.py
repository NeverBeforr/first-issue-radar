"""Read-only local viewer for the First Issue Radar release (stdlib only)."""
import argparse
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, build_opener

if __package__:
    from .snapshot import NAMES, validate
else:  # The archive contains start.py and snapshot.py side by side.
    from snapshot import NAMES, validate


SOURCES = (
    "https://first-issue-radar.pages.dev/api/v2/snapshot",
    "https://raw.githubusercontent.com/NeverBeforr/first-issue-radar/pulse-data/snapshot.json",
)
MIME = {
    ".html": "text/html; charset=utf-8", ".txt": "text/plain; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
    ".woff": "font/woff", ".woff2": "font/woff2",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_batch():
    """Request one current public batch without forwarding browser input."""
    opener = build_opener(NoRedirect())
    opener.addheaders = [("User-Agent", "First-Issue-Radar/0.2.2"), ("Accept", "application/json")]
    for url in SOURCES:
        try:
            with opener.open(url, timeout=8) as response:
                if response.status != 200 or response.geturl() != url:
                    continue
                payload = response.read(8_000_001)
            if len(payload) <= 8_000_000:
                return validate(json.loads(payload), publishing=True)
        except HTTPError as exc:
            exc.close()
        except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError):
            continue
    return None


class BatchReader:
    """Share a fetch across the three parallel browser requests, never across reloads."""
    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}
        self.deadline = 0

    def read(self, path):
        with self.lock:
            if path not in self.pending or time.monotonic() >= self.deadline:
                self.pending.clear()
                data = fetch_batch()
                self.pending = {
                    f"/data/{key}.json": json.dumps(data[key], ensure_ascii=False).encode() if data else None
                    for key in NAMES
                }
                self.deadline = time.monotonic() + 3
            return self.pending.pop(path)


def make_handler(site):
    # Build a fixed in-memory route map. No URL is ever interpreted as a filesystem path.
    files = {}
    for src in site.rglob("*"):
        name = src.relative_to(site).as_posix()
        if not src.is_file() or src.is_symlink() or not src.resolve().is_relative_to(site.resolve()):
            continue
        if name in ("index.html", "LICENSE.txt", "pulse.svg") or (
            name.startswith("_nuxt/") and src.suffix in MIME and not any(
                part.startswith(".") for part in name.split("/")
            )
        ):
            files["/" + name] = (MIME[src.suffix], src.read_bytes())
    files["/"] = files["/index.html"]
    reader = BatchReader()
    data_paths = {f"/data/{key}.json" for key in NAMES}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            port = self.server.server_port
            if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                self.send_error(403)
                return
            path = self.path.partition("?")[0]
            if path in data_paths:
                content_type, content = MIME[".json"], reader.read(path)
                if content is None:
                    self.send_error(503, "Current snapshot unavailable")
                    return
            elif path in files:
                content_type, content = files[path]
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(content)

    return Handler


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4185)
    handler = make_handler(Path(__file__).resolve().parent / "site")
    with ThreadingHTTPServer(("127.0.0.1", parser.parse_args().port), handler) as server:
        print(f"First Issue Radar  http://127.0.0.1:{server.server_port}/  (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
