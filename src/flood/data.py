"""Which pictures are used for what."""

import csv
import random
from pathlib import Path

from flood.views import clear_picture, view_of

# Caltrans views left out: standing water, a bay or a channel in sight, no road, or no video (checked by eye 2026-12-24)
CALTRANS_OUT = {
    "hwy80atchilesrdjeoeb3", "i710954northofsr47", "sr22155grandstreet", "tv958sr84atkgotowers",
    "tv984i80atatchadbournerd", "tvr29i580lowerdeckpier34", "us101southofsr36lookingnorthc013",
}  # fmt: skip


def read(path):
    with open(path, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def labelled(split: str) -> list[dict]:
    """Test pictures of one split, each with its camera view, its clear picture and its camera-day."""
    rows = [r for r in read("labels/eval_v2.csv") if r["split"] == split]
    for r in rows:
        r["view"] = view_of(r["camera"], r["time_utc"])
        r["clear"] = clear_picture(r["view"], r["night"])
        r["day"] = f"{r['camera']} {r['time_utc'][:10]}"
    return rows


def masks(part: str) -> list[dict]:
    """Pictures with a water mask: train, val (one in ten, never trained on) or webcoos (one fixed road camera)."""
    rows = read("data/masks/index.csv")
    if part == "webcoos":
        return [r for r in rows if r["use"] == "test"]
    rows = [r for r in rows if r["use"] == "train"]
    random.Random(0).shuffle(rows)
    n = len(rows) // 10
    return rows[:n] if part == "val" else rows[n:]


def no_water() -> list[str]:
    """Caltrans road pictures, dry or wet, with no standing water."""
    rows = read("data/caltrans/index.csv")
    return [r["path"] for r in rows if Path(r["path"]).parent.name not in CALTRANS_OUT]
