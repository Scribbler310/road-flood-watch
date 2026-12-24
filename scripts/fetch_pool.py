"""Pick a spread of real TinyCamML pictures and download them (about 1.7 GB). Safe to rerun."""

import argparse
import collections
import csv
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flood.tinycam import fetch, index, parse, sun_elevation

DATA = Path("data/tinycam")
WANT = {  # camera: (published flooded, published not flooded)
    "CAM_BF_01": (180, 120),
    "CAM_CB_01": (70, 40),
    "TIMESTAMP": (90, 50),
    "CAM_CB_03": (80, 50),
    "I2024": (0, 40),
}


def spread(items, n, rng):
    """Take n items, going round the 3-hour blocks so no single flood fills the set."""
    blocks = collections.defaultdict(list)
    for it in items:
        blocks[it["time"].date(), it["time"].hour // 3].append(it)
    queues = [rng.sample(blocks[k], len(blocks[k])) for k in sorted(blocks)]
    rng.shuffle(queues)
    out = []
    while len(out) < n and any(queues):
        for q in queues:
            if q and len(out) < n:
                out.append(q.pop())
    return out


def choose():
    rng, groups, seen = random.Random(0), collections.defaultdict(list), set()
    for row in index(DATA / "index.json"):
        info = parse(row["name"])
        if info and (info["camera"], info["time"]) not in seen:
            seen.add((info["camera"], info["time"]))
            groups[info["camera"], info["published"]].append({**row, **info})
    pool = []
    for cam, (wet, dry) in WANT.items():
        pool += spread(groups[cam, "flooded"], wet, rng) + spread(groups[cam, "not_flooded"], dry, rng)
    return pool


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=80, help="stop after this long; rerun to continue")
    limit = time.time() + ap.parse_args().seconds
    pool = choose()
    for p in pool:
        p["path"] = DATA / "pictures" / p["camera"] / Path(p["name"]).name
        p["night"] = "" if p["camera"] == "I2024" else int(sun_elevation(p["time"]) < -4)
    with open(DATA / "pool.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["path", "camera", "place", "time_utc", "night", "published"])
        for p in pool:
            w.writerow(
                [p["path"].as_posix(), p["camera"], p["place"], p["time"].isoformat(), p["night"], p["published"]]
            )

    def job(p):
        if time.time() > limit:
            return "later"
        try:
            fetch(p, p["path"])
            return "ok"
        except OSError as e:
            time.sleep(5)
            return f"failed {type(e).__name__}"

    with ThreadPoolExecutor(3) as ex:
        print(
            len(pool),
            "chosen,",
            round(sum(p["size"] for p in pool) / 1e9, 2),
            "GB;",
            collections.Counter(ex.map(job, pool)),
        )
