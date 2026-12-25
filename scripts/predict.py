"""Run one water model over a set of pictures and keep its water maps, so scoring can be redone without the GPU.

Sets: tune (tuning cameras), val and webcoos (pictures with masks), locked (only at the very end).
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image

from flood import data, segment


def key(path: str) -> str:
    return hashlib.sha1(path.encode()).hexdigest()[:16]


def pictures(name: str) -> list[str]:
    if name in ("tune", "locked"):
        rows = data.labelled(name)
        return sorted({r["path"] for r in rows} | {r["clear"] for r in rows if r["clear"]})
    return [r["image"] for r in data.masks(name)]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="clipseg, grounded, scene, or a weights file")
    ap.add_argument("sets", nargs="+")
    ap.add_argument("--name", help="folder under runs/, default the model name")
    args = ap.parse_args()
    kinds = {"clipseg": segment.ClipSeg, "grounded": segment.GroundedSam, "scene": segment.Scene}
    model = kinds[args.model]() if args.model in kinds else segment.Trained(args.model)
    out = Path("runs") / (args.name or args.model)
    out.mkdir(parents=True, exist_ok=True)
    took = []
    for s in args.sets:
        for p in pictures(s):
            im = segment.load(p)
            t = time.perf_counter()
            y = model(im)
            took.append((time.perf_counter() - t) * 1000)
            k = 512 / max(im.size)
            y = segment.resize(y, round(im.height * k), round(im.width * k))
            Image.fromarray((y * 255).round().astype("uint8")).save(out / f"{key(p)}.png")
        print(args.model, s, len(pictures(s)), flush=True)
    ms = float(np.median(took[3:]))
    (out / "speed.json").write_text(json.dumps({"ms_per_picture": round(ms, 1)}))
    print(f"{ms:.0f} ms per picture")
