"""Compare the live rules, played over recordings, with our own labels of the same pictures.

The dataset's own label is a poor yardstick here: it counts puddles cars can pass, and misses some water in the way.
"""

import csv
import json
from pathlib import Path

from evaluate import commit
from play import events, facts, play, rows

from flood.live.state import Rules
from flood.metrics import interval, share

CAMERAS = {"TIMESTAMP": "used to choose the alert line", "CAM_CB_03": "check", "CAM_BF_01": "check"}


def part(got: list[dict]) -> dict:
    """Shares of labelled pictures where the camera was in an alert, or showed at least some water."""
    water, clear = [g["water"] for g in got], [not g["water"] for g in got]
    alert = [g["state"] == "water" for g in got]
    some = [g["state"] in ("water", "some water") for g in got]
    pick = lambda x, i: [x[k] for k in i]  # noqa: E731
    day = [g["day"] for g in got]
    out = {"water": sum(water), "clear": sum(clear)}
    for name, on in (("alert", alert), ("some_or_alert", some)):
        out[name] = {
            "on_water": sum(a and b for a, b in zip(on, water, strict=True)),
            "on_clear": sum(a and b for a, b in zip(on, clear, strict=True)),
            "recall_ci": interval(lambda i, on=on: share(pick(on, i), pick(water, i)), day),
            "false_ci": interval(lambda i, on=on: share(pick(on, i), pick(clear, i)), day),
        }
    return out


if __name__ == "__main__":
    with open("labels/eval_v2.csv", encoding="utf8", newline="") as f:
        labels = {(r["camera"], r["time_utc"][:16]): r for r in csv.DictReader(f) if r["output"] != "not sure"}
    out = {"eval_set": Path("labels/VERSION").read_text().strip(), "commit": commit(), "rules": vars(Rules())}
    for learn, by_time in ((False, False), (True, False), (True, True)):
        every = {}
        for cam, use in CAMERAS.items():
            todo = rows(cam)
            steps = play(cam, todo, facts(cam, todo), Rules(), learn, by_time)
            every[cam] = [
                {"state": s["state"], "water": r["output"] == "water", "day": cam + s["time"][:10]}
                for s in steps
                if (r := labels.get((cam, s["time"][:16])))
            ]
            e = {k: v for k, v in events(steps).items() if k not in ("missed", "false")}
            out[f"{cam} learn={learn}{' by_time' if by_time else ''}"] = {
                "use": use,
                "against_dataset_label": e,
                "against_our_labels": part(every[cam]),
            }
        check = every["CAM_CB_03"] + every["CAM_BF_01"]
        out[f"check cameras learn={learn}{' by_time' if by_time else ''}"] = part(check)
    Path("results/recordings.json").write_text(json.dumps(out, indent=1) + "\n")
    for k, v in out.items():
        if "learn" in k:
            print(k, json.dumps(v.get("against_our_labels", v)))
