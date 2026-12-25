"""Turn results/ into results/summary.csv and the table for docs/RESULTS.md. Changes no scores."""

import csv
import json
from pathlib import Path

NAMES = {
    "masks_only compared": "**Water finder trained on public outlines, chosen setup**",
    "masks_only alone": "Same, without the clear picture",
    "with_roads compared": "Same, plus daytime Caltrans roads (33%)",
    "night_roads compared": "Same, plus day and night Caltrans roads (15%)",
    "masks_only + gemma4-12b_alone": "Chosen setup, then gemma4:12b checks the flags",
    "gemma4-12b_alone alone": "gemma4:12b on its own",
    "clipseg compared": "CLIPSeg, not trained by us",
    "scene compared": "EoMT ADE20K, not trained by us",
    "grounded compared": "Grounding DINO + SAM 2.1, not trained by us",
}


def load(name):
    return json.loads(Path(f"results/{name}.json").read_text())


def tuning(name):
    if " + " in name:
        return load(f"ask_{name.split(' + ')[1]}")["both"]
    run, way = name.rsplit(" ", 1)
    return load(f"ask_{run}")["alone"] if run.startswith("gemma") else load(run)[f"tune_{way}"]


def cell(s, k):
    lo, hi = s[f"{k}_ci"]
    n = s["water"] if k == "recall" else s["pictures"] - s["water"]
    return f"{round(s[k] * n)}/{n}, {s[k]:.0%} [{lo:.0%} to {hi:.0%}]"


if __name__ == "__main__":
    final, rows = load("locked"), []
    print(
        "| Setup | Locked: floods found | Locked: false alarms | on wet roads | Tuning: floods | Tuning: false alarms |"
    )
    print("|---|---|---|---|---|---|")
    for name, title in NAMES.items():
        a, b = final["scores"][name], tuning(name)
        print(
            f"| {title} | {cell(a, 'recall')} | {cell(a, 'false_alarm')} | {a['false_alarm_wet']:.0%}"
            f" | {b['recall']:.0%} | {b['false_alarm']:.0%} |"
        )
        for part, s in (("locked", a), ("tune", b)):
            keep = {k: round(v, 4) for k, v in s.items() if isinstance(v, (int, float))}
            rows.append({"setup": name, "part": part, "eval_set": final["eval_set"], "commit": final["commit"]} | keep)
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open("results/summary.csv", "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
