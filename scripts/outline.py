"""Page for drawing where the road is in each Austin camera. Open http://localhost:8766.

A scene model proposes the outline. Pictures are fetched into memory, shown, and gone when this stops.
Only the outlines are saved, in config/austin.json.
"""

import io
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

from flood.live import austin
from flood.segment import Scene, load, resize

OUT = Path("config/austin.json")
PAGE = Path(__file__).with_name("outline.html")


def propose(p: np.ndarray) -> list:
    """Outlines of the largest road areas, as fractions of the picture."""
    p = resize(p, 360, 480)
    mask = cv2.morphologyEx((p > 0.5).astype("uint8"), cv2.MORPH_OPEN, np.ones((7, 7)))
    shapes, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for s in sorted(shapes, key=cv2.contourArea, reverse=True)[:2]:
        if cv2.contourArea(s) > 0.02 * mask.size:
            s = cv2.approxPolyDP(s, 5, True)[:, 0]
            out.append([[round(x / 480, 3), round(y / 360, 3)] for x, y in s.tolist()])
    return out


def saved() -> dict:
    return json.loads(OUT.read_text()) if OUT.exists() else {}


def valid(d: dict, ids) -> bool:
    ok = d.get("id") in ids and isinstance(d.get("use"), bool) and isinstance(d.get("road"), list)
    pts = [xy for part in d["road"] for xy in part] if ok else []
    return ok and all(len(p) >= 3 for p in d["road"]) and all(0 <= v <= 1 for xy in pts for v in xy)


if __name__ == "__main__":
    cams, pictures, model = [], {}, Scene(Scene.ROAD)

    def fetch():
        """The newest picture of every camera, with a proposed outline."""
        fresh = []
        with austin.client() as http:
            for c in austin.cameras(http):
                im = load(io.BytesIO(austin.picture(http, c["picture"])))
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=90)
                pictures[c["id"]] = buf.getvalue()
                fresh.append({"id": c["id"], "name": c["name"], "proposed": propose(model(im))})
        cams[:] = fresh
        return time.monotonic()

    fetched = fetch()

    class Handler(BaseHTTPRequestHandler):
        def send(self, body: bytes, kind: str, code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                return self.send(PAGE.read_bytes(), "text/html; charset=utf-8")
            if self.path == "/state":
                global fetched
                if time.monotonic() - fetched > 1800:  # opened again later, perhaps in daylight
                    fetched = fetch()
                return self.send(json.dumps({"cameras": cams, "saved": saved()}).encode(), "application/json")
            body = pictures.get(self.path.removeprefix("/pic/"))
            self.send(body or b"not found", "image/jpeg" if body else "text/plain", 200 if body else 404)

        def do_POST(self):
            # Other websites cannot send JSON here without the browser asking first.
            if self.path != "/save" or self.headers.get("Content-Type") != "application/json":
                return self.send(b"bad request", "text/plain", 400)
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if not valid(d, pictures):
                return self.send(b"bad request", "text/plain", 400)
            all_ = saved()
            name = next(c["name"] for c in cams if c["id"] == d["id"])
            all_[d["id"]] = {"name": name, "use": d["use"], "road": d["road"] if d["use"] else []}
            tmp = OUT.with_suffix(".part")
            tmp.write_text(json.dumps(all_, indent=1) + "\n")
            tmp.replace(OUT)
            self.send(b"{}", "application/json")

        def log_message(self, *_):
            pass

    print(f"open http://localhost:8766, {len(cams)} cameras", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8766), Handler).serve_forever()
