"""Backend: serves the console and a small JSON API.  python server.py"""
import argparse, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).parent


def make_handler(data):
    class Handler(BaseHTTPRequestHandler):
        def send(self, body, kind="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/":
                return self.send((ROOT / "web/index.html").read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/summary":
                obj = {k: data[k] for k in ("t0", "intervals", "summary", "vendors", "stats")}
            elif url.path in ("/api/incidents", "/api/suspects", "/api/grid"):
                obj = data[url.path.rsplit("/", 1)[1]]
            elif url.path == "/api/cell":
                cell = parse_qs(url.query).get("id", [""])[0]
                if cell not in data["series"]:
                    return self.send(b'{"error":"unknown cell"}', code=404)
                obj = {"cell": cell, "series": data["series"][cell], "grid": data["grid"][cell]}
            else:
                return self.send(b'{"error":"not found"}', code=404)
            self.send(json.dumps(obj).encode())

        def log_message(self, *args):
            pass

    return Handler


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="out/results.json")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    if not Path(a.results).exists():
        raise SystemExit("Run the pipeline first: python -m pipeline.main")
    data = json.loads(Path(a.results).read_text())
    print(f"Console: http://localhost:{a.port}")
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(data)).serve_forever()
