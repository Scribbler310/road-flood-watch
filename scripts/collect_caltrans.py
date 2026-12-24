"""Collect ordinary road pictures from 60 Caltrans cameras, so training also sees dry and wet roads.

One picture per camera per round. Stored locally only, never committed or published.
"""

import argparse
import collections
import csv
import datetime as dt
import hashlib
import io
import json
import random
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path("data/caltrans")
DISTRICTS = (1, 3, 4, 7, 8, 12)  # north coast to Orange County, for a mix of weather
PER_DISTRICT = 10


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "road-flood-watch"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def usable(b: bytes) -> bool:
    """False for anything that is not a picture, and for the mostly white "Temporarily Unavailable" card."""
    try:
        a = np.asarray(Image.open(io.BytesIO(b)).convert("L"))
    except OSError:
        return False
    return float((a > 250).mean()) < 0.6


def working(cams, n):
    """The first n cameras that return a real picture right now."""
    out = []
    for c in cams:
        if len(out) == n:
            break
        time.sleep(0.5)
        try:
            if usable(get(c["url"])):
                out.append(c)
        except OSError:
            pass
    return out


def cameras():
    cache = OUT / "cameras.json"
    if not cache.exists():
        rng, picked = random.Random(0), []
        for d in DISTRICTS:
            data = json.loads(get(f"https://cwwp2.dot.ca.gov/data/d{d}/cctv/cctvStatusD{d:02d}.json"))["data"]
            urls = [
                {"district": d, "name": c["cctv"]["location"]["locationName"], "url": u}
                for c in data
                if c["cctv"]["inService"] == "true"
                and (u := c["cctv"]["imageData"]["static"]["currentImageURL"]).startswith("https://cwwp2.dot.ca.gov/")
            ]
            picked += working(rng.sample(urls, min(len(urls), 3 * PER_DISTRICT)), PER_DISTRICT)
        OUT.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(picked, indent=0))
    return json.loads(cache.read_text())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--minutes", type=int, default=30, help="between rounds, at least 2")
    args = ap.parse_args()
    cams, index = cameras(), OUT / "index.csv"
    failed, seen = collections.Counter(), set()
    if index.exists():
        seen = {r["sha256"] for r in csv.DictReader(open(index, encoding="utf8"))}
    if args.rounds > 1:
        time.sleep(120)  # the camera check above may have just asked for these pictures
    for k in range(args.rounds):
        start, count = time.time(), collections.Counter()
        for c in cams:
            if failed[c["url"]] >= 3:
                count["camera dropped"] += 1
                continue
            time.sleep(0.5)
            try:
                b = get(c["url"])
            except OSError:
                failed[c["url"]] += 1
                count["failed"] += 1
                continue
            failed[c["url"]] = 0
            h = hashlib.sha256(b).hexdigest()
            if h in seen or not usable(b):  # unchanged picture, or a "no signal" card
                count["skipped"] += 1
                continue
            seen.add(h)
            now = dt.datetime.now(dt.UTC)
            p = OUT / "pictures" / Path(c["url"]).stem / f"{now:%Y%m%d_%H%M%S}.jpg"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
            new = not index.exists()
            with open(index, "a", encoding="utf8", newline="") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["path", "district", "name", "time_utc", "sha256"])
                w.writerow([p.as_posix(), c["district"], c["name"], now.isoformat(timespec="seconds"), h])
            count["saved"] += 1
        print(f"round {k + 1}", dict(count), flush=True)
        if k + 1 < args.rounds:
            time.sleep(max(120, max(2, args.minutes) * 60 - (time.time() - start)))
