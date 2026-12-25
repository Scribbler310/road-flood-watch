"""Watch the Austin crossing cameras. Runs on Windows for the graphics card; the rest runs in Docker.

Pictures stay in memory. The newest one per camera is served to the dashboard and lost when this stops.
"""

import argparse
import datetime as dt
import io
import json
import logging
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import httpx

from flood.live import austin
from flood.live.store import Store
from flood.live.watch import Watch
from flood.segment import Trained, load

EVERY = 180  # seconds between rounds, so at most one picture per camera in 3 minutes
SLOW = 900  # seconds between rain and crossing checks
SILENT = dt.timedelta(minutes=20)
MODEL = "masks_only"
log = logging.getLogger("monitor")


def live_server(pictures: dict, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = pictures.get(self.path.removeprefix("/live/").removesuffix(".jpg"))
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "image/jpeg" if body else "text/plain")
            self.send_header("Cache-Control", "no-store")  # browsers must not keep it on disk either
            self.send_header("Content-Length", str(len(body or b"")))
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *_):
            pass

    Thread(target=ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever, daemon=True).start()


class Monitor:
    def __init__(self, http, store, model, config: dict):
        self.http, self.store, self.model = http, store, model
        self.config, self.pictures, self.watches = config, {}, {}
        self.crossings, self.status, self.gauges, self.slow_at = [], {}, [], None

    def slow(self, now) -> None:
        """Rain and crossing status. Old values are dropped on failure, so nothing is trusted on stale data."""
        try:
            self.gauges = austin.rain(self.http, now=now)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            self.gauges = []
            log.warning("no rain data: %s", type(e).__name__)
        try:
            self.crossings = austin.crossings(self.http)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning("no crossing data: %s", type(e).__name__)
            return
        for c in self.crossings:
            old = self.status.get(c["id"])
            if old != c["status"] and (old or c["status"] == "closed"):
                self.store.closure(c, first=old is None, time=now)
            self.status[c["id"]] = c["status"]

    def start(self) -> None:
        now = dt.datetime.now(dt.UTC)
        self.status = self.store.statuses()
        self.slow(now)
        self.slow_at = time.monotonic()
        cams = []
        for c in austin.cameras(self.http):
            set_up = self.config.get(c["id"])
            if set_up and set_up["use"]:
                near = austin.crossing_of(c, self.crossings)
                cams.append(c | {"road": set_up["road"], "crossing_id": near and near["id"]})
        self.store.setup(cams)
        self.watches = {c["id"]: Watch(c) for c in cams}
        log.info("watching %d cameras", len(cams))

    def round(self) -> None:
        now = dt.datetime.now(dt.UTC)
        if time.monotonic() - self.slow_at >= SLOW:
            self.slow(now)
            self.slow_at = time.monotonic()
        for c in austin.cameras(self.http):
            w = self.watches.get(c["id"])
            if not w:
                continue
            if c["picture"] == w.last or now - c["time"] > SILENT:
                if now - c["time"] > SILENT:
                    self.pictures.pop(c["id"], None)
                    self.store.state(c["id"], "no picture", "no new picture for 20 minutes", None)
                continue
            try:
                self.one(w, c)
            except (httpx.HTTPError, OSError) as e:  # OSError covers a broken picture
                self.store.state(c["id"], "no picture", type(e).__name__, None)
                log.warning("%s: %s", c["name"], type(e).__name__)
            time.sleep(0.3)

    def one(self, w: Watch, c: dict) -> None:
        im = load(io.BytesIO(austin.picture(self.http, c["picture"])))
        w.last = c["picture"]
        t = time.perf_counter()
        water = self.model(im)
        ms = (time.perf_counter() - t) * 1000
        near = self.status.get(w.info["crossing_id"])
        r = w.look(im, water, c["time"], near, austin.rain_near(c, self.gauges))
        self.store.reading(c["id"], c["time"], ms=ms, model=MODEL, **r)
        if row := w.track_alert(r, c["time"]):
            self.store.alert(c["id"], *row)
        self.store.state(c["id"], r["state"], r["note"], c["time"])
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        self.pictures[c["id"]] = buf.getvalue()


def env(name: str) -> str:
    """From the environment, or from the local .env file that Docker Compose also reads."""
    if name not in os.environ and Path(".env").exists():
        for line in Path(".env").read_text().splitlines():
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())
    return os.environ[name]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/austin.json", help="road outlines, made with scripts/outline.py")
    config = json.loads(Path(ap.parse_args().config).read_text(encoding="utf-8"))
    store = Store(f"postgresql://flood:{env('DB_PASSWORD')}@127.0.0.1:5441/flood")
    with austin.client() as http:
        m = Monitor(http, store, Trained(f"runs/{MODEL}/weights.pt"), config)
        m.start()
        live_server(m.pictures, 8092)
        wait = EVERY
        while True:
            begun = time.monotonic()
            try:
                m.round()
                wait = EVERY
            except (httpx.HTTPError, KeyError, ValueError) as e:
                wait = min(wait * 2, 3600)  # the site is struggling: ask less often
                log.warning("round failed: %s, next in %d s", type(e).__name__, wait)
            if not store.flush():
                log.warning("database away, %d rows waiting", len(store.waiting))
            time.sleep(max(120, wait - (time.monotonic() - begun)))
