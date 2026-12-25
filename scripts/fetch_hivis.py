"""River cameras with their gauge readings, for a check that needs no labels: more height should mean more water.

Cameras are chosen by how much their gauge moved, before any model sees them. Pictures: U.S. Geological Survey.
"""

import csv
import datetime as dt
import json
import random
import time
from pathlib import Path

import httpx
import numpy as np

OUT = Path("data/hivis")
NIMS = "https://api.waterdata.usgs.gov/nims/v0"
GAUGE = "https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items"
START, END = dt.date(2026, 9, 1), dt.date(2026, 12, 20)
TRY, KEEP, DAYS = 60, 10, 24


def noon(cam: dict, day: dt.date) -> dt.datetime:
    """Midday by the sun, in UTC."""
    return dt.datetime.combine(day, dt.time(12), dt.UTC) - dt.timedelta(hours=float(cam["lng"]) / 15)


def heights(http, cam: dict) -> dict:
    """Gauge height in feet at midday, per day."""
    ask = {"f": "json", "monitoring_location_id": f"USGS-{cam['nwisId']}", "parameter_code": "00065", "limit": 20000}
    ask |= {"datetime": f"{START}T00:00:00Z/{END}T23:59:59Z", "skipGeometry": "true", "properties": "time,value"}
    r = http.get(GAUGE, params=ask)
    r.raise_for_status()
    got = sorted((dt.datetime.fromisoformat(f["properties"]["time"]), float(f["properties"]["value"]))
                 for f in r.json()["features"] if f["properties"]["value"] is not None)  # fmt: skip
    if not got:
        return {}
    t = np.array([a.timestamp() for a, _ in got])
    out = {}
    for k in range((END - START).days + 1):
        day = START + dt.timedelta(k)
        want = noon(cam, day).timestamp()
        near = int(np.abs(t - want).argmin())
        if abs(t[near] - want) < 1800:
            out[day] = got[near][1]
    return out


def picture(http, cam: dict, day: dt.date) -> tuple[str, bytes] | None:
    mid = noon(cam, day)
    ask = {"camId": cam["camId"], "limit": 50}
    ask |= {k: f"{mid + dt.timedelta(minutes=m):%Y-%m-%dT%H:%M:%SZ}" for k, m in (("after", -31), ("before", 31))}
    r = http.get(f"{NIMS}/listFiles", params=ask)
    names = r.json() if r.status_code == 200 else []
    if not isinstance(names, list) or not names:
        return None
    name = names[len(names) // 2]
    im = http.get(cam["smallDir"] + name)
    return (name, im.content) if im.status_code == 200 else None


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=40, headers={"User-Agent": "road-flood-watch"}) as http:
        cams = json.loads((OUT / "cameras.json").read_text(encoding="utf8"))
        cams = [c for c in cams if c.get("nwisId") and not c.get("hideCam") and c.get("smallDir")]
        cams = [c for c in cams if (c.get("newestImageDT") or "") > "2026-12-20"]
        found = []
        for c in random.Random(0).sample(cams, TRY):
            try:
                h = heights(http, c)
            except (httpx.HTTPError, ValueError, KeyError) as e:
                print(c["camId"], type(e).__name__, flush=True)
                continue
            if len(h) >= 60:
                v = np.array(list(h.values()))
                found.append((float(np.percentile(v, 98) - np.percentile(v, 10)), c, h))
            time.sleep(0.3)
        print(len(found), "of", TRY, "have a gauge height most days", flush=True)
        found.sort(key=lambda x: -x[0])
        rows, kept = [], 0
        for spread, c, h in found:
            days = sorted(h, key=h.get)  # lowest to highest water, then evenly through that order
            days = [days[k] for k in np.linspace(0, len(days) - 1, DAYS).round().astype(int)]
            (OUT / c["camId"]).mkdir(exist_ok=True)
            mine = []
            for d in days:
                if got := picture(http, c, d):
                    p = OUT / c["camId"] / f"{d}.jpg"
                    p.write_bytes(got[1])
                    mine.append(
                        {"camera": c["camId"], "day": d, "height_ft": h[d], "path": p.as_posix(), "file": got[0]}
                    )
                time.sleep(0.3)
            print(f"{c['camId']}: rose {spread:.1f} ft, {len(mine)} pictures", flush=True)
            if len(mine) >= 16:
                rows += mine
                kept += 1
            if kept == KEEP:
                break
    with open(OUT / "index.csv", "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "pictures,", kept, "cameras")
