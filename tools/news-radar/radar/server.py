"""Local-only web server: serves the report and records Useful/Noise feedback.

Binds to 127.0.0.1 so nothing is reachable from the network.
"""
import functools
import http.server
import json
import webbrowser
from datetime import datetime, timezone

from .markets import Cache


class Handler(http.server.SimpleHTTPRequestHandler):
    feedback_path = None
    quotes = None  # markets.Cache: live prices for the "Markets now" strip

    def do_GET(self):
        if self.path.split("?")[0] == "/quotes" and self.quotes is not None:
            body = json.dumps(self.quotes.get()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/feedback":
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            self.send_error(403, "cross-site request refused")
            return
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= 4096:
            self.send_error(413)
            return
        try:
            data = json.loads(self.rfile.read(n))
        except ValueError:
            self.send_error(400)
            return
        vote = data.get("vote")
        if vote not in ("useful", "noise"):
            self.send_error(400)
            return
        rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "id": str(data.get("id", ""))[:40],
               "vote": vote, "title": str(data.get("title", ""))[:200]}
        with open(self.feedback_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def serve(data_dir, port=8765, markets=()):
    Handler.feedback_path = data_dir / "feedback.jsonl"
    Handler.quotes = Cache(list(markets)) if markets else None
    handler = functools.partial(Handler, directory=str(data_dir / "site"))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"News Radar page: {url}  (press Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
