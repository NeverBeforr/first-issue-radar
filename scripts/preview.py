"""Serve only Pulse's static build, on loopback, without using the Windows .js MIME mapping."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
from functools import partial


class StaticFiles(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".css": "text/css",
        ".svg": "image/svg+xml",
        ".json": "application/json",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4184)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / ".output" / "public"
    if not (root / "index.html").is_file() or not (root / "data/metadata.json").is_file():
        parser.error("请先执行 python -m collector 并运行 npm run generate")
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(StaticFiles, directory=str(root))) as server:
        print(f"Pulse http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
