"""Prepare a recorded flood for the dashboard's replay page: scores, states and alerts, worked out by the live rules."""

import argparse
import datetime as dt
import json
from pathlib import Path

from play import facts, play, rows, runs

from flood.live.state import Rules
from flood.views import VIEWS, view_of

CREDIT = (
    "Pictures: TinyCamML, zenodo.org/records/16740295, CC BY 4.0, made smaller. Dark strip: the dataset's own label."
)
OUT = Path("data/replay")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("camera")
    ap.add_argument("start", help="first day, UTC, such as 2024-08-06")
    ap.add_argument("end", help="last day, included")
    ap.add_argument("title")
    args = ap.parse_args()
    todo = rows(args.camera)
    steps = play(
        args.camera, todo, facts(args.camera, todo), Rules(), learn=True, by_time=True
    )  # from the start, so lines are learned
    steps = [s for s in steps if args.start <= s["time"][:10] <= args.end]
    views = {view_of(args.camera, s["time"]) for s in steps}
    if len(views) > 1:
        raise SystemExit(f"the camera moved in this period ({sorted(views)}): choose days with one view")
    t = [dt.datetime.fromisoformat(s["time"]) for s in steps]
    alerts = runs([s["state"] == "water" for s in steps], t, gap=dt.timedelta(minutes=13))
    for s in steps:
        s["picture"] = "/replay/" + s["picture"].removeprefix("data/stream/")
        s["score"] = s["score"] and round(s["score"], 3)
        s["cut"] = round(s["cut"], 3)
        s["time"] = s["time"].replace("+00:00", "Z")
    iso = lambda x: x.isoformat().replace("+00:00", "Z")  # noqa: E731
    d = {
        "title": args.title, "credit": CREDIT, "road": VIEWS[views.pop()]["road"], "steps": steps,
        "alerts": [{"started": iso(a), "ended": iso(b)} for a, b in alerts],
    }  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"{args.camera}_{args.start}.json"
    f.write_text(json.dumps(d), encoding="utf8")
    print(f, len(steps), "pictures,", len(alerts), "alerts")
