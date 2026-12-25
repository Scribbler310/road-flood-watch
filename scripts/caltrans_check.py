"""False alarms on Caltrans roads with no standing water (checked by eye). Says nothing about finding floods.

The chosen model never saw these cameras. The road is what a scene model calls road in the camera's first pictures,
and the fifth picture is the clear one the rest are compared with.
"""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from evaluate import commit
from predict import key

from flood import data
from flood.metrics import interval
from flood.segment import Scene, Trained, load, resize

OUT, CUT, CAPTION, FIRST = Path("runs/caltrans"), 0.074, 24, 5


def maps(paths: list[str]) -> None:
    """Water and road maps, kept so the scoring can be redone without the GPU."""
    todo = [p for p in paths if not (OUT / f"{key(p)}.npz").exists()]
    if not todo:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    water, road = Trained("runs/masks_only/weights.pt"), Scene(Scene.ROAD)
    for p in todo:
        im = load(p)
        im = im.crop((0, 0, im.width, im.height - CAPTION))
        w, r = ((resize(m(im), 180, 240) * 255).astype("uint8") for m in (water, road))
        np.savez_compressed(OUT / f"{key(p)}.npz", w=w, r=r)


if __name__ == "__main__":
    time = {r["path"]: r["time_utc"] for r in data.read("data/caltrans/index.csv")}
    paths, by, rows = data.no_water(), defaultdict(list), []
    maps(paths)
    for p in paths:
        by[Path(p).parent.name].append(p)
    for cam, ps in by.items():
        ps.sort(key=time.get)
        got = [np.load(OUT / f"{key(p)}.npz") for p in ps]
        road = np.median([g["r"] / 255 for g in got[:8]], axis=0) > 0.5
        if road.mean() < 0.02 or len(ps) <= FIRST:
            continue
        clear = got[FIRST - 1]["w"] / 255
        for p, g in zip(ps[FIRST:], got[FIRST:], strict=True):
            rows.append((cam, time[p] > data.SUNSET, float(np.clip(g["w"] / 255 - clear, 0, 1)[road].mean()) >= CUT))
    out = {"commit": commit(), "cameras": len({r[0] for r in rows})}
    for name, night in (("day", False), ("dusk and night", True)):
        hit, cam = np.array([r[2] for r in rows if r[1] == night]), [r[0] for r in rows if r[1] == night]
        ci = interval(lambda i, hit=hit: hit[i].mean(), cam)
        out[name] = {"pictures": len(hit), "false_alarms": int(hit.sum()), "share": float(hit.mean()), "ci": ci}
        print(name, out[name])
    Path("results/caltrans.json").write_text(json.dumps(out, indent=1) + "\n")
