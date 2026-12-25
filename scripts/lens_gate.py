"""Would "not sure when the picture outside the road is blurred" remove lens false alarms and keep the floods?

Sharpness off the road is compared with the same view's clear picture. Every cut is shown, none is picked.
The locked camera was already used, so its rows are a before and after and not a blind test.
"""

import csv
import json
from pathlib import Path

import cv2
import numpy as np
from evaluate import at_size, commit, pixel_cut, road_score
from PIL import Image

from flood import data
from flood.live.look import small
from flood.metrics import auroc, overlap
from flood.views import roads

RUN, CUT = "masks_only", 0.0739


def off_road(path: str, view: str) -> float:
    gray = small(Image.open(path))
    road = np.any(roads(view, *gray.shape), axis=0).astype("uint8")
    away = cv2.dilate(road, np.ones((15, 15), "uint8")) == 0
    return float(np.abs(cv2.Laplacian(gray.astype("float32"), cv2.CV_32F))[away].mean())


out = {"commit": commit(), "model": RUN, "cut": CUT}
lens = {r["path"] for r in csv.DictReader(open("labels/failures.csv", encoding="utf8")) if "lens" in r["cause"]}
for split in ("tune", "locked"):
    rows = [r for r in data.labelled(split) if r["output"] != "not sure" and r["clear"]]
    hit = np.array([road_score(RUN, r, True) >= CUT for r in rows])
    water = np.array([r["output"] == "water" for r in rows])
    bad = np.array([r["path"] in lens for r in rows])
    left = np.array([off_road(r["path"], r["view"]) / off_road(r["clear"], r["view"]) for r in rows])
    out[split] = {
        "pictures": len(rows),
        "water": int(water.sum()),
        "auroc_flood_blurrier_than_false_alarm": auroc(-left[hit], water[hit]),
        "gates": [
            {
                "sharpness_left_under": g,
                "floods_alerted": int((hit & water & (left >= g)).sum()),
                "false_alarms": int((hit & ~water & (left >= g)).sum()),
                "lens_false_alarms": int((hit & ~water & bad & (left >= g)).sum()),
                "clear_pictures_not_sure": int((~hit & ~water & (left < g)).sum()),
            }
            for g in (0, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
        ],
    }
    print(split, len(rows), "blur auroc", round(out[split]["auroc_flood_blurrier_than_false_alarm"], 2))
    for g in out[split]["gates"]:
        print("  ", *g.values())

cut, n = pixel_cut(RUN), np.zeros(3)
found = true_all = both = 0
for r in data.masks("webcoos"):
    true = np.asarray(Image.open(r["mask"])) > 127
    p = at_size(RUN, r["image"], true.shape) >= cut
    n += overlap(p, true)
    found, true_all, both = found + p.sum(), true_all + true.sum(), both + (p & true).sum()
out["webcoos_outline"] = {
    "pixel_cut": cut,
    "marked_water_that_is_water": float(both / found),
    "water_that_was_marked": float(both / true_all),
}
print(out["webcoos_outline"])
Path("results/lens_gate.json").write_text(json.dumps(out, indent=1) + "\n")
