"""Choose the 300 pictures to label, spread over camera, day and night, water and lens rain.

SigLIP2 only sorts pictures so each kind is present. Its scores are not labels, and the page does not show them.
"""

import collections
import csv
import json
import random
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoModel, AutoProcessor

MODEL = "google/siglip2-base-patch16-384"
COUNT = {"CAM_BF_01": 140, "CAM_CB_01": 40, "TIMESTAMP": 50, "CAM_CB_03": 50, "I2024": 20}
LOCKED = {"BF"}  # whole place kept unseen until the final test
REPEATS = 20
WATER = ["a street covered with flood water", "a dry street"]
RAIN = ["a photo through a lens covered with raindrops", "a clear photo of a street"]


def scores(rows):
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model, proc = AutoModel.from_pretrained(MODEL).to(dev).eval(), AutoProcessor.from_pretrained(MODEL)
    text = proc(text=[t.lower() for t in WATER + RAIN], padding="max_length", max_length=64, return_tensors="pt").to(
        dev
    )
    for k in range(0, len(rows), 16):
        pics = []
        for r in rows[k : k + 16]:
            with Image.open(r["path"]) as im:
                im.draft("RGB", (1000, 1000))
                pics.append(im.convert("RGB"))
        with torch.inference_mode():
            s = model(**text, **proc(images=pics, return_tensors="pt").to(dev)).logits_per_image.float().cpu()
        for r, v in zip(rows[k : k + 16], s.tolist(), strict=True):
            r["water"], r["rain"] = v[0] - v[1], v[2] - v[3]


def pick(rows, n, rng):
    """Go round the groups (night, published label, water third, rainiest quarter) taking one at a time."""
    water = sorted(r["water"] for r in rows)
    rain = sorted(r["rain"] for r in rows)
    groups = collections.defaultdict(list)
    for r in rows:
        third = sum(r["water"] > water[len(water) * k // 3] for k in (1, 2))
        groups[r["night"], r["published"], third, r["rain"] > rain[len(rain) * 3 // 4]].append(r)
    queues = [rng.sample(groups[k], len(groups[k])) for k in sorted(groups)]
    out = []
    while len(out) < n:
        for q in queues:
            if q and len(out) < n:
                out.append(q.pop())
    return out


if __name__ == "__main__":
    dst = Path("labels/queue.json")
    if dst.exists():
        raise SystemExit("labels/queue.json exists. Changing it would orphan labels already made.")
    rows = [r for r in csv.DictReader(open("data/tinycam/pool.csv", encoding="utf8")) if Path(r["path"]).exists()]
    print(len(rows), "pictures in the pool")
    scores(rows)
    rng = random.Random(0)
    chosen = [r for cam, n in COUNT.items() for r in pick([r for r in rows if r["camera"] == cam], n, rng)]
    for r in chosen:
        r["split"] = "locked" if r["place"] in LOCKED else "tune"
    order = rng.sample(chosen, len(chosen))
    order += [{**r, "repeat": True} for r in rng.sample(order[:200], REPEATS)]
    keep = ("path", "camera", "place", "split", "time_utc", "night", "published", "repeat")
    dst.write_text(json.dumps([{k: r[k] for k in keep if k in r} for r in order], indent=0))
    for key in ("camera", "split", "night", "published"):
        print(key, dict(collections.Counter(r[key] for r in chosen)))
