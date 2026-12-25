"""Fetch unbroken stretches of the TinyCamML archive (one picture every 6 minutes) for testing alerts over time.

Neighbours in the zip are read together, to keep the number of requests small. Pictures are saved at most 1024 wide.
"""

import argparse
import csv
import io
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

from PIL import Image

from flood.tinycam import AGENT, URL, index, parse

OUT = Path("data/stream")
PIECE, GAP = 48_000_000, 2_000_000


def groups(items):
    """Runs of files that lie close together in the zip."""
    out = []
    for i in sorted(items, key=lambda i: i["offset"]):
        end = i["offset"] + 300 + len(i["name"]) + i["packed"]
        if out and i["offset"] - out[-1]["end"] < GAP and end - out[-1]["start"] < PIECE:
            out[-1]["items"].append(i)
            out[-1]["end"] = end
        else:
            out.append({"start": i["offset"], "end": end, "items": [i]})
    return out


def get(start, end, tries=6):
    for k in range(tries):
        try:
            req = urllib.request.Request(URL, headers={**AGENT, "Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            wait = 60 if getattr(e, "code", 0) == 429 else 5 * 2**k
            print("retry in", wait, "s:", e, flush=True)
            time.sleep(wait)
    raise SystemExit("gave up")


def unpack(piece, start, i) -> bytes:
    b = piece[i["offset"] - start :]
    a = 30 + int.from_bytes(b[26:28], "little") + int.from_bytes(b[28:30], "little")
    raw = b[a : a + i["packed"]]
    if i["method"] == 8:
        raw = zlib.decompress(raw, -15)
    if zlib.crc32(raw) != i["crc"]:
        raise OSError(f"checksum mismatch: {i['name']}")
    return raw


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("camera")
    ap.add_argument("month", help="such as 2022-06")
    ap.add_argument("--every", type=int, default=1, help="keep one picture in this many")
    args = ap.parse_args()
    rows = {}
    for i in index(Path("data/tinycam/index.json")):
        p = parse(i["name"])
        if p and p["camera"] == args.camera and str(p["time"]).startswith(args.month):
            rows[p["time"]] = i | p
    rows = [rows[t] for t in sorted(rows)][:: args.every]
    out = OUT / args.camera
    out.mkdir(parents=True, exist_ok=True)
    for r in rows:
        r["path"] = out / f"{r['time']:%Y%m%d_%H%M%S}.jpg"
    todo = groups([r for r in rows if not r["path"].exists()])
    print(args.camera, len(rows), "pictures,", len(todo), "requests", flush=True)
    for g in todo:
        piece = memoryview(get(g["start"], g["end"]))
        for r in g["items"]:
            im = Image.open(io.BytesIO(unpack(piece, g["start"], r))).convert("RGB")
            im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            im.save(r["path"], quality=90)
        time.sleep(1)
    with open(out / f"{args.month}.csv", "w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["path", "camera", "time_utc", "published"])
        w.writerows([r["path"].as_posix(), args.camera, r["time"].isoformat(), r["published"]] for r in rows)
    print("done", flush=True)
