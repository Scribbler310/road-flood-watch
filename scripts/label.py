"""Labelling page. Run it, open http://localhost:8765, use the keyboard. Every answer is saved at once."""

import csv
import datetime as dt
import io
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

QUEUE = Path("labels/queue.json")
KEYS = {"1": "dry", "2": "wet", "3": "puddle", "4": "part", "5": "covered", "0": "unsure"}
HELP = {
    "1": "Dry",
    "2": "Wet, no standing water",
    "3": "Puddle, cars can pass",
    "4": "Water in the way, some road visible",
    "5": "Road covered",
    "0": "Cannot tell",
}

PAGE = Path(__file__).with_name("label.html").read_text(encoding="utf8")


def read(out: Path) -> dict[int, dict]:
    """Latest answer per picture. Changed answers stay in the file as earlier rows."""
    if not out.exists():
        return {}
    back = {v: k for k, v in KEYS.items()}
    with open(out, encoding="utf8", newline="") as f:
        return {int(r["n"]): {"key": back[r["label"]], "rain": r["rain"] == "1"} for r in csv.DictReader(f)}


def make_handler(queue: list[dict], out: Path):
    class Handler(BaseHTTPRequestHandler):
        def send(self, body: bytes, kind: str, code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                return self.send(PAGE.replace("__HELP__", json.dumps(HELP)).encode(), "text/html; charset=utf-8")
            if self.path == "/state":
                a = read(out)
                skip = [n for n, q in enumerate(queue) if q.get("skip")]
                state = {"total": len(queue), "done": len(a), "answers": a, "skip": skip}
                return self.send(json.dumps(state).encode(), "application/json")
            n = self.path.removeprefix("/pic/")
            if n.isdigit() and int(n) < len(queue):
                with Image.open(queue[int(n)]["path"]) as im:
                    im.draft("RGB", (1600, 1600))
                    im = im.convert("RGB")
                    im.thumbnail((1600, 1200))
                    buf = io.BytesIO()
                    im.save(buf, "JPEG", quality=92)
                return self.send(buf.getvalue(), "image/jpeg")
            self.send(b"not found", "text/plain", 404)

        def do_POST(self):
            # Only this page may save: other websites cannot send JSON here without the browser asking first.
            if self.path != "/save" or self.headers.get("Content-Type") != "application/json":
                return self.send(b"bad request", "text/plain", 400)
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if d.get("key") not in KEYS or d.get("n") not in range(len(queue)):
                return self.send(b"bad request", "text/plain", 400)
            q, new = queue[d["n"]], not out.exists()
            with open(out, "a", encoding="utf8", newline="") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["n", "path", "label", "rain", "saved_utc"])
                now = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
                w.writerow([d["n"], q["path"], KEYS[d["key"]], int(bool(d.get("rain"))), now])
            self.send(b"{}", "application/json")

        def log_message(self, *a):
            pass

    return Handler


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "labels/labels.csv")
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    queue = json.loads(Path(sys.argv[3] if len(sys.argv) > 3 else QUEUE).read_text())
    print(f"Open http://localhost:{port}  (Ctrl+C stops it, answers are already saved)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), make_handler(queue, out)).serve_forever()
