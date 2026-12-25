"""Collect pictures the chosen setup may have got wrong, for tagging by eye. Writes runs/failures/ (not in git).

Three sources: our labelled pictures, checked Caltrans roads (none has standing water), and the recordings. The
recordings only have the dataset's own label, so those are candidates until someone has looked at them.
"""

import csv
import random
from collections import defaultdict
from pathlib import Path

import numpy as np
from evaluate import road_score, water_map
from PIL import Image, ImageDraw
from play import SMALL, facts, play, rows
from predict import key

from flood import data
from flood.live.state import Rules
from flood.segment import resize
from flood.views import VIEWS, view_of

CUT = 0.0739  # the Phase 2 cut, one picture at a time
OUT = Path("runs/failures")
PER_DAY = 2


def labelled() -> list[dict]:
    out = []
    for split in ("locked", "tune"):
        for r in data.labelled(split):
            s = road_score("masks_only", r, True)
            if r["output"] != "not sure" and (s >= CUT) != (r["output"] == "water"):
                kind = "missed" if r["output"] == "water" else "false alarm"
                out.append({"source": split, "path": r["path"], "kind": kind, "score": s, "label": r["label"]})
    return out


def caltrans() -> list[dict]:
    """No clear picture and no drawn outline here: the road comes from a scene model."""
    out = []
    for p in data.no_water():
        z = np.load(f"runs/caltrans/{key(p)}.npz")
        on = z["r"] > 127
        if on.mean() > 0.02 and (s := float(z["w"][on].mean() / 255)) >= CUT:
            out.append({"source": "caltrans", "path": p, "kind": "false alarm", "score": s, "label": ""})
    return out


def recordings() -> list[dict]:
    known, out = {r["path"].split("/")[-1] for r in data.read("labels/eval_v2.csv")}, []
    for cam in ("TIMESTAMP", "CAM_CB_03", "CAM_BF_01"):
        todo, days = rows(cam), defaultdict(list)
        for s in play(cam, todo, facts(cam, todo), Rules(), False):
            hit, flooded = s["score"] is not None and s["score"] >= CUT, s["published"] == "flooded"
            if s["score"] is None or hit == flooded or s["picture"].split("/")[-1] in known:
                continue
            kind = "missed" if flooded else "false alarm"
            days[kind, s["time"][:10]].append(
                {"source": "recording", "path": s["picture"], "kind": kind, "score": s["score"], "label": ""}
                | {"view": view_of(cam, s["time"])}
            )
        for d in days.values():
            out += random.Random(0).sample(d, min(PER_DAY, len(d)))
    return out


def tile(n: int, r: dict, got: dict) -> Image.Image:
    """The picture, and beside it the water the model saw (blue) with the road outline."""
    im = Image.open(r["path"]).convert("RGB")
    if r["source"] == "caltrans":  # the maps were made without the caption bar
        im = im.crop((0, 0, im.width, im.height - 24))
    im = im.resize((480, 360))
    if r["source"] == "caltrans":
        z = np.load(f"runs/caltrans/{key(r['path'])}.npz")
        w, parts = z["w"] / 255, []
    else:
        w = got[r["path"]] if r["path"] in got else water_map("masks_only", r["path"])
        name = r.get("view") or next(
            x["view"] for s in ("locked", "tune") for x in data.labelled(s) if x["path"] == r["path"]
        )
        parts = VIEWS[name]["road"]
    w = resize(np.asarray(w, "float32"), 360, 480)[..., None]
    side = Image.fromarray((np.asarray(im) * (1 - 0.7 * w) + np.array([0, 90, 255]) * 0.7 * w).astype("uint8"))
    for p in parts:
        ImageDraw.Draw(side).polygon([(x * 480, y * 360) for x, y in p], outline=(255, 220, 0), width=2)
    both = Image.new("RGB", (960, 376))
    both.paste(im, (0, 16))
    both.paste(side, (480, 16))
    ImageDraw.Draw(both).text(
        (4, 2), f"{n}  {r['source']}  {r['kind']}  {r['score']:.2f}  {r['label']}  {Path(r['path']).name}"
    )
    return both


if __name__ == "__main__":
    import hashlib

    todo = [*labelled(), *caltrans(), *recordings()]
    got = {}
    for cam in ("TIMESTAMP", "CAM_CB_03", "CAM_BF_01"):
        z = facts(cam, rows(cam))
        for r in todo:
            if r["source"] == "recording" and (h := hashlib.sha1(r["path"].encode()).hexdigest()) in z:
                got[r["path"]] = z[h][:-2].reshape(SMALL)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "candidates.csv", "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, ["n", "source", "kind", "score", "label", "path"], extrasaction="ignore")
        w.writeheader()
        w.writerows({"n": n} | r | {"score": round(r["score"], 3)} for n, r in enumerate(todo))
    for k in range(0, len(todo), 8):
        sheet = Image.new("RGB", (1920, 4 * 376))
        for i, r in enumerate(todo[k : k + 8]):
            sheet.paste(tile(k + i, r, got), (960 * (i % 2), 376 * (i // 2)))
        sheet.save(OUT / f"sheet_{k // 8:02}.jpg", quality=85)
    kinds = defaultdict(int)
    for r in todo:
        kinds[r["source"], r["kind"]] += 1
    print(dict(kinds))
