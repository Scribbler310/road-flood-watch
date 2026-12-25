"""Small quality gate for CI: water outlines on a few river pictures, on a CPU. Fails if IoU drops too far.

It catches broken loading, resizing or weights. It is not a measure of how well floods on roads are found.
Pictures: U.S. Geological Survey, public domain. Outlines were drawn by hand (tests/frames/outlines.json).
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from flood.metrics import iou_f1, overlap
from flood.segment import Trained, load, resize

HERE = Path("tests/frames")
MARGIN = 0.03


def outline(parts: list, size: tuple[int, int]) -> np.ndarray:
    im = Image.new("1", size)
    for part in parts:
        ImageDraw.Draw(im).polygon([(x * size[0], y * size[1]) for x, y in part], fill=1)
    return np.array(im)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("weights")
    ap.add_argument("--save", action="store_true", help="write the baseline instead of checking against it")
    args = ap.parse_args()
    model, counts = Trained(args.weights), []
    for name, parts in json.loads((HERE / "outlines.json").read_text()).items():
        im = load(HERE / name)
        true = outline(parts, im.size)
        counts.append(overlap(resize(model(im), im.height, im.width) >= 0.5, true))
        print(f"{name}: IoU {iou_f1(counts[-1])[0]:.3f}")
    iou = iou_f1(counts)[0]
    base = HERE / "baseline.json"
    if args.save:
        base.write_text(json.dumps({"iou": round(iou, 4), "pictures": len(counts)}) + "\n")
    want = json.loads(base.read_text())["iou"]
    print(f"IoU {iou:.3f}, baseline {want:.3f}, may drop by {MARGIN}")
    sys.exit("The water outlines got worse." if iou < want - MARGIN else 0)
