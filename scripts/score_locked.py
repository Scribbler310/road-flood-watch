"""Score the locked camera, once. Nothing is chosen here: every threshold is read from the tuning results.

Without --final it rehearses on the tuning cameras, where it must repeat the numbers already in results/.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from evaluate import commit, label_scores, road_score, show
from evaluate_ask import output_scores

from flood import data

OUT = Path("results/locked.json")


def tuned(name: str) -> dict:
    return json.loads(Path(f"results/{name}.json").read_text())


def score(split: str, main: str, runs: list[str], asks: list[str]) -> dict:
    rows, out = data.labelled(split), {}
    for run in dict.fromkeys([main, *runs]):
        for way, compare in (("alone", False), ("compared", True)):
            cut = tuned(run)[f"tune_{way}"]["cut"]
            out[f"{run} {way}"] = label_scores(rows, [road_score(run, r, compare) for r in rows], cut)
    for name in asks:
        t = tuned(f"ask_{name}")
        if t["first_stage"] != main:
            raise SystemExit(f"{name} was tuned behind {t['first_stage']}, not {main}: rerun evaluate_ask.py {main}")
        got = json.loads(Path(f"runs/ask/{name}.json").read_text())
        said = [got[r["path"]]["answer"] for r in rows]
        flagged = [road_score(main, r, True) >= t["cut"] for r in rows]
        out[f"{name} alone"] = output_scores(rows, said)
        out[f"{main} + {name}"] = output_scores(
            rows, [a if on else "clear" for a, on in zip(said, flagged, strict=True)]
        )
    return out


def differences(got: dict, main: str) -> list[str]:
    """Rehearsal check: names whose recall or false alarms differ from the saved tuning result."""
    bad = []
    for name, s in got.items():
        if " + " in name:
            old = tuned(f"ask_{name.split(' + ')[1]}")["both"]
        else:
            run, way = name.rsplit(" ", 1)
            old = (
                tuned(f"ask_{run}")["alone"] if Path(f"results/ask_{run}.json").exists() else tuned(run)[f"tune_{way}"]
            )
        bad += [name] if not np.allclose([s["recall"], s["false_alarm"]], [old["recall"], old["false_alarm"]]) else []
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("main", help="the chosen water finder, decided before this runs")
    ap.add_argument("--runs", nargs="*", default=[], help="other water finders for the table")
    ap.add_argument("--asks", nargs="*", default=[], help="vision-language runs for the table")
    ap.add_argument("--final", action="store_true", help="score the locked camera")
    args = ap.parse_args()
    if args.final and OUT.exists():
        raise SystemExit("results/locked.json exists: the locked camera has already been scored")
    got = score("locked" if args.final else "tune", args.main, args.runs, args.asks)
    for name, s in got.items():
        show(name, s)
    if args.final:
        info = {"eval_set": Path("labels/VERSION").read_text().strip(), "commit": commit(), "main": args.main}
        OUT.write_text(json.dumps(info | {"scores": got}, indent=1) + "\n")
    else:
        bad = differences(got, args.main)
        print("rehearsal matches the tuning results" if not bad else f"DIFFERENT: {bad}")
