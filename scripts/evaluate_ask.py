"""Score the vision-language answers, alone and as a second check on the water finder. Tuning cameras only."""

import argparse
import json
from pathlib import Path

import numpy as np
from evaluate import road_score, save, share, show

from flood import data
from flood.metrics import auroc, interval

RANK = {"clear": 0.0, "not sure": 0.5, "water": 1.0}


def flag_cut(score, water, keep=0.95) -> float:
    """Highest cut that still flags this share of the flooded pictures. The second check can only remove flags."""
    s = np.sort(np.asarray(score, float)[np.asarray(water, bool)])
    return float(s[int(np.floor((1 - keep) * len(s) + 1e-9))])


def output_scores(rows, answer) -> dict:
    """Scores for clear, water or not sure answers. "Not sure" on a flooded picture is not a hit, and is reported."""
    keep = [k for k, r in enumerate(rows) if r["output"] != "not sure"]
    rows, answer = [rows[k] for k in keep], np.array([answer[k] for k in keep])
    water = np.array([r["output"] == "water" for r in rows])
    label, day = np.array([r["label"] for r in rows]), [r["day"] for r in rows]
    night, hit = np.array([r["night"] == "1" for r in rows]), answer == "water"
    unsure = answer == "not sure"
    return {
        "pictures": len(rows),
        "water": int(water.sum()),
        "days": len(set(day)),
        "recall": share(hit, water),
        "recall_ci": interval(lambda i: share(hit[i], water[i]), day),
        "false_alarm": share(hit, ~water),
        "false_alarm_ci": interval(lambda i: share(hit[i], ~water[i]), day),
        "auroc": auroc([RANK[a] for a in answer], water),
        "not_sure_on_water": share(unsure, water),
        "not_sure_on_clear": share(unsure, ~water),
        "missed": share(answer == "clear", water),
        "recall_night": share(hit, water & night),
        "false_alarm_night": share(hit, ~water & night),
        **{f"false_alarm_{k}": share(hit, label == k) for k in ("dry", "wet", "puddle")},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", help="water finder under runs/, used for the first stage")
    args = ap.parse_args()
    rows = data.labelled("tune")
    water = np.array([r["output"] == "water" for r in rows])
    score = np.array([road_score(args.run, r, compare=True) for r in rows])
    cut = flag_cut(score, water)
    flagged = score >= cut
    print(f"first stage {args.run}: cut {cut:.4f} flags {flagged.sum()} of {len(rows)}")
    for f in sorted(Path("runs/ask").glob("*.json")):
        got = json.loads(f.read_text())
        if any(r["path"] not in got for r in rows):
            print(f"{f.stem}: unfinished, {len(got)} answers")
            continue
        said = [got[r["path"]]["answer"] for r in rows]
        ms = float(np.median([got[r["path"]]["ms"] for r in rows]))
        alone = output_scores(rows, said)
        both = output_scores(rows, [a if on else "clear" for a, on in zip(said, flagged, strict=True)])
        save(f"ask_{f.stem}", {"ms_per_picture": ms, "first_stage": args.run, "cut": cut, "alone": alone, "both": both})
        show(f"{f.stem} {ms:.0f} ms", alone)
        show("   as second check", both)
        print(f"   not sure on water {both['not_sure_on_water']:.2f}, called clear {both['missed']:.2f}")
