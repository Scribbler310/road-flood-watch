"""Score saved water maps and answers. Thresholds come from the tuning cameras only.

E1: how well the water outline matches (val, webcoos). E3: is there water on the road (tune, or locked at the very end).
"""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from predict import key

from flood import data
from flood.metrics import auroc, best_threshold, interval, iou_f1, overlap, share
from flood.views import roads


def water_map(run: str, path: str) -> np.ndarray:
    return np.asarray(Image.open(Path("runs") / run / f"{key(path)}.png"), "float32") / 255


def at_size(run: str, path: str, shape) -> np.ndarray:
    im = Image.open(Path("runs") / run / f"{key(path)}.png")
    return np.asarray(im.resize(shape[::-1], Image.Resampling.BILINEAR), "float32") / 255


def road_score(run: str, row: dict, compare: bool) -> float:
    """Mean chance of water over the wettest road in view.

    With compare, only what the clear picture did not already show counts.
    """
    now = water_map(run, row["path"])
    if compare and row["clear"]:
        clear = water_map(run, row["clear"])
        if clear.shape == now.shape:
            now = np.clip(now - clear, 0, 1)
    return max(float(now[on].mean()) for on in roads(row["view"], *now.shape))


def mask_scores(run: str, part: str, cut: float) -> dict:
    counts = []
    for r in data.masks(part):
        true = np.asarray(Image.open(r["mask"])) > 127
        p = Image.open(Path("runs") / run / f"{key(r['image'])}.png").resize(
            true.shape[::-1], Image.Resampling.BILINEAR
        )
        counts.append(overlap(np.asarray(p) / 255 >= cut, true))
    counts = np.array(counts)
    iou, f1 = iou_f1(counts)
    ci = interval(lambda i: iou_f1(counts[i])[0], range(len(counts)))
    return {"pictures": len(counts), "iou": iou, "f1": f1, "iou_ci": ci}


def label_scores(rows: list[dict], score, cut: float) -> dict:
    """Pictures labelled "not sure" have no right answer, so they are left out and counted."""
    sure = np.array([r["output"] != "not sure" for r in rows])
    rows, score = [r for r, s in zip(rows, sure, strict=True) if s], np.asarray(score, float)[sure]
    water = np.array([r["output"] == "water" for r in rows])
    night = np.array([r["night"] == "1" for r in rows])
    label = np.array([r["label"] for r in rows])
    day, hit = [r["day"] for r in rows], score >= cut
    return {
        "pictures": len(rows), "not_sure_left_out": int((~sure).sum()), "water": int(water.sum()),
        "days": len(set(day)), "cut": cut,
        "recall": share(hit, water), "recall_ci": interval(lambda i: share(hit[i], water[i]), day),
        "false_alarm": share(hit, ~water), "false_alarm_ci": interval(lambda i: share(hit[i], ~water[i]), day),
        "auroc": auroc(score, water), "auroc_ci": interval(lambda i: auroc(score[i], water[i]), day, n=500),
        "recall_night": share(hit, water & night), "false_alarm_night": share(hit, ~water & night),
        "false_alarm_wet": share(hit, label == "wet"), "false_alarm_puddle": share(hit, label == "puddle"),
        "false_alarm_dry": share(hit, label == "dry"),
    }  # fmt: skip


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def save(name: str, result: dict):
    Path("results").mkdir(exist_ok=True)
    info = {"model": name, "eval_set": Path("labels/VERSION").read_text().strip(), "commit": commit()}
    Path(f"results/{name}.json").write_text(json.dumps(info | result, indent=1) + "\n")


def show(name: str, s: dict):
    lo, hi = s["recall_ci"]
    a, b = s["false_alarm_ci"]
    print(
        f"{name:26} auroc {s['auroc']:.3f} | recall {s['recall']:.2f} [{lo:.2f}-{hi:.2f}] of {s['water']}"
        f" | false alarms {s['false_alarm']:.2f} [{a:.2f}-{b:.2f}] wet {s['false_alarm_wet']:.2f}"
        f" puddle {s['false_alarm_puddle']:.2f} dry {s['false_alarm_dry']:.2f}"
    )


def pixel_cut(run: str) -> float:
    """Zero-shot models are not calibrated, so each gets the pixel cut that suits the val pictures best."""
    cuts = np.arange(0.05, 0.95, 0.05)
    counts = np.zeros((len(cuts), 3))
    for r in data.masks("val"):
        true = np.asarray(Image.open(r["mask"])) > 127
        p = Image.open(Path("runs") / run / f"{key(r['image'])}.png").resize(
            true.shape[::-1], Image.Resampling.BILINEAR
        )
        p = np.asarray(p) / 255
        counts += [overlap(p >= c, true) for c in cuts]
    return float(cuts[int(np.argmax([iou_f1(c)[0] for c in counts]))])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="folders under runs/")
    args = ap.parse_args()
    rows = data.labelled("tune")
    water = np.array([r["output"] == "water" for r in rows])
    sure = np.array([r["output"] != "not sure" for r in rows])
    for run in args.runs:
        cut = pixel_cut(run)
        out = {"pixel_cut": cut} | {p: mask_scores(run, p, cut) for p in ("val", "webcoos")}
        out |= json.loads((Path("runs") / run / "speed.json").read_text())
        print(f"{run}: IoU val {out['val']['iou']:.3f}, webcoos {out['webcoos']['iou']:.3f}, cut {cut:.2f}")
        for name, compare in (("alone", False), ("compared", True)):
            score = np.array([road_score(run, r, compare) for r in rows])
            out[f"tune_{name}"] = label_scores(rows, score, best_threshold(score[sure], water[sure]))
            show(f"  {name}", out[f"tune_{name}"])
        save(run, out)
