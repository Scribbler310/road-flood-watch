"""Does the model see more water when the river gauge reads higher? No labels needed.

Spearman correlation per camera between gauge height and the mean chance of water over the whole picture.
"""

import json
import sys
from pathlib import Path

import numpy as np
from evaluate import commit
from scipy.stats import spearmanr

from flood import data
from flood.segment import Trained, load

if __name__ == "__main__":
    names, out = sys.argv[1:] or ["masks_only"], {}
    rows = data.read("data/hivis/index.csv")
    cams = list(dict.fromkeys(r["camera"] for r in rows))
    for name in names:
        model = Trained(f"runs/{name}/weights.pt")
        seen = [float(model(load(r["path"])).mean()) for r in rows]
        got = {}
        for c in cams:
            pick = [k for k, r in enumerate(rows) if r["camera"] == c]
            h, w = [float(rows[k]["height_ft"]) for k in pick], [round(seen[k], 4) for k in pick]
            got[c] = {
                "pictures": len(pick),
                "spearman": round(float(spearmanr(h, w)[0]), 3),
                "height_ft": h,
                "water": w,
            }
            print(f"{name} {c}: {got[c]['spearman']:.2f} over {len(pick)} pictures, {min(h):.1f} to {max(h):.1f} ft")
        s = np.array([g["spearman"] for g in got.values()])
        boot = np.random.default_rng(0).choice(s, (2000, len(s))).mean(axis=1)
        mean, ci = round(float(s.mean()), 3), [round(float(x), 3) for x in np.percentile(boot, [2.5, 97.5])]
        print(f"{name}: mean {mean} {ci} over {len(s)} cameras")
        out[name] = {"mean_spearman": mean, "ci_by_camera": ci, "cameras": got}
    Path("results/gauge.json").write_text(json.dumps({"commit": commit(), "models": out}) + "\n")
